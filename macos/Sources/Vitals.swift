// Takes the computer's pulse.
//
// Everything here is measured by asking macOS, on this Mac, and goes nowhere else. What
// cannot be measured is nil, and the screen says "n/a". No guessing, no rounding up.
//
// It only works while the panel is visible, so a hidden panel costs nothing.

import CoreWLAN
import Darwin
import Foundation
import IOKit
import IOKit.ps

struct Vitals {
    var cores: [Double] = []  // 0...1 each
    var memoryUsed: Double?  // bytes
    var memoryTotal = Double(ProcessInfo.processInfo.physicalMemory)
    var gpu: Double?  // 0...1
    /// macOS tells us the network's name only if the user allowed location.
    var wifiName: String?
    var wifiSignal: Int?  // dBm: -30 is superb, -90 is hopeless
    var wifiSpeed: Double?  // Mbit/s agreed with the router, not the internet speed
    var download: Double?  // bytes per second
    var upload: Double?
    var battery: Double?  // 0...1
    var charging = false
    var diskFree: Double?
    var diskTotal: Double?
    var heat = ProcessInfo.processInfo.thermalState
    var uptime = ProcessInfo.processInfo.systemUptime
    var busiest: [(name: String, share: Double)] = []  // 1.0 is one full core

    var cpu: Double? { cores.isEmpty ? nil : cores.reduce(0, +) / Double(cores.count) }
    var memory: Double? { memoryTotal > 0 ? memoryUsed.map { $0 / memoryTotal } : nil }
}

final class VitalsReader {
    private var lastTicks: [[UInt32]] = []
    private var lastBytes: (at: Double, down: UInt64, up: UInt64)?
    private var lastWork: (at: Double, time: [pid_t: UInt64])?
    private var disk: (at: Double, free: Double, total: Double)?
    private var wifiReading: (at: Double, name: String?, signal: Int?, speed: Double?)?
    private var ethernetIndices: (at: Double, map: [UInt16: Bool])?
    private let wifi = CWWiFiClient.shared()
    private let tick: Double = {
        var base = mach_timebase_info_data_t()
        mach_timebase_info(&base)
        return Double(base.numer) / Double(base.denom) / 1e9
    }()

    /// The first reading has no speeds in it, because a speed needs two readings.
    func read() -> Vitals {
        let now = ProcessInfo.processInfo.systemUptime
        var vitals = Vitals()
        vitals.cores = cores()
        vitals.memoryUsed = memory()
        vitals.gpu = gpu()
        if wifiReading == nil || now - wifiReading!.at >= 10 { wifiReading = readWifi(now) }
        vitals.wifiName = wifiReading?.name
        vitals.wifiSignal = wifiReading?.signal
        vitals.wifiSpeed = wifiReading?.speed
        if let (down, up) = traffic(at: now) {
            if let last = lastBytes, now > last.at, down >= last.down, up >= last.up {
                vitals.download = Double(down - last.down) / (now - last.at)
                vitals.upload = Double(up - last.up) / (now - last.at)
            }
            lastBytes = (now, down, up)
        }
        (vitals.battery, vitals.charging) = battery()
        if disk == nil || now - disk!.at > 60 { disk = diskSpace(now) }
        vitals.diskFree = disk?.free
        vitals.diskTotal = disk?.total
        vitals.busiest = busiest(now)
        return vitals
    }

    /// Wi-Fi queries talk to airportd over synchronous XPC, so read each field once and throttle.
    private func readWifi(_ now: Double) -> (at: Double, name: String?, signal: Int?, speed: Double?) {
        guard let interface = wifi.interface(), interface.powerOn() else { return (now, nil, nil, nil) }
        let signal = interface.rssiValue()
        guard signal != 0 else { return (now, nil, nil, nil) }
        let speed = interface.transmitRate()
        return (now, interface.ssid(), signal, speed > 0 ? speed : nil)
    }

    private func cores() -> [Double] {
        var count = natural_t()
        var info: processor_info_array_t?
        var size = mach_msg_type_number_t()
        let host = mach_host_self()
        defer { mach_port_deallocate(mach_task_self_, host) }
        guard host_processor_info(host, PROCESSOR_CPU_LOAD_INFO, &count, &info, &size) == KERN_SUCCESS, let info
        else { return [] }
        defer {
            vm_deallocate(mach_task_self_, vm_address_t(bitPattern: info), vm_size_t(size) * vm_size_t(MemoryLayout<integer_t>.size))
        }
        let states = Int(CPU_STATE_MAX)
        let ticks = (0..<Int(count)).map { core in
            (0..<states).map { UInt32(bitPattern: info[core * states + $0]) }
        }
        defer { lastTicks = ticks }
        guard lastTicks.count == ticks.count else { return [] }
        return zip(lastTicks, ticks).map { old, new in
            let spent = zip(old, new).map { Double($1 &- $0) }
            let total = spent.reduce(0, +)
            return total > 0 ? 1 - spent[Int(CPU_STATE_IDLE)] / total : 0
        }
    }

    /// The same sum as "Memory Used" in Activity Monitor: apps, wired and compressed.
    private func memory() -> Double? {
        var stats = vm_statistics64()
        var size = mach_msg_type_number_t(MemoryLayout<vm_statistics64>.size / MemoryLayout<integer_t>.size)
        let host = mach_host_self()
        defer { mach_port_deallocate(mach_task_self_, host) }
        let result = withUnsafeMutablePointer(to: &stats) {
            $0.withMemoryRebound(to: integer_t.self, capacity: Int(size)) {
                host_statistics64(host, HOST_VM_INFO64, $0, &size)
            }
        }
        guard result == KERN_SUCCESS else { return nil }
        let apps = Double(stats.internal_page_count) - Double(stats.purgeable_count)
        let pages = apps + Double(stats.wire_count) + Double(stats.compressor_page_count)
        return pages * Double(getpagesize())
    }

    private func gpu() -> Double? {
        var iterator = io_iterator_t()
        guard IOServiceGetMatchingServices(kIOMainPortDefault, IOServiceMatching("IOAccelerator"), &iterator) == KERN_SUCCESS
        else { return nil }
        defer { IOObjectRelease(iterator) }
        var found: Double?
        while case let service = IOIteratorNext(iterator), service != 0 {
            defer { IOObjectRelease(service) }
            let stats = IORegistryEntryCreateCFProperty(service, "PerformanceStatistics" as CFString, kCFAllocatorDefault, 0)?
                .takeRetainedValue() as? [String: Any]
            if let percent = stats?["Device Utilization %"] as? Int {
                found = max(found ?? 0, min(Double(percent) / 100, 1))
            }
        }
        return found
    }

    /// Bytes in and out over Wi-Fi and cable since the Mac started. Tunnels such as a VPN
    /// are left out, because their traffic already passes through these.
    private func traffic(at now: Double) -> (UInt64, UInt64)? {
        var request: [Int32] = [CTL_NET, PF_ROUTE, 0, 0, NET_RT_IFLIST2, 0]
        var size = 0
        guard sysctl(&request, 6, nil, &size, nil, 0) == 0, size > 0 else { return nil }
        var buffer = [UInt8](repeating: 0, count: size)
        guard sysctl(&request, 6, &buffer, &size, nil, 0) == 0 else { return nil }
        var down: UInt64 = 0
        var up: UInt64 = 0
        buffer.withUnsafeBytes { raw in
            var offset = 0
            while offset + MemoryLayout<if_msghdr>.size <= size {
                let head = raw.loadUnaligned(fromByteOffset: offset, as: if_msghdr.self)
                if head.ifm_msglen == 0 { break }
                if Int32(head.ifm_type) == RTM_IFINFO2, offset + MemoryLayout<if_msghdr2>.size <= size {
                    let full = raw.loadUnaligned(fromByteOffset: offset, as: if_msghdr2.self)
                    if isEthernet(full.ifm_index, at: now) {
                        down += full.ifm_data.ifi_ibytes
                        up += full.ifm_data.ifi_obytes
                    }
                }
                offset += Int(head.ifm_msglen)
            }
        }
        return (down, up)
    }

    /// Remembers which interface numbers are Wi-Fi or cable ("en*"), refreshed once a minute.
    /// Calling `if_indextoname` in a loop runs `getifaddrs` for every interface on every tick.
    private func isEthernet(_ index: UInt16, at now: Double) -> Bool {
        if ethernetIndices == nil || now - ethernetIndices!.at > 60 {
            var map: [UInt16: Bool] = [:]
            var list: UnsafeMutablePointer<ifaddrs>?
            if getifaddrs(&list) == 0, let first = list {
                defer { freeifaddrs(first) }
                var cursor: UnsafeMutablePointer<ifaddrs>? = first
                while let item = cursor {
                    if let addr = item.pointee.ifa_addr, addr.pointee.sa_family == UInt8(AF_LINK) {
                        let idx = addr.withMemoryRebound(to: sockaddr_dl.self, capacity: 1) { $0.pointee.sdl_index }
                        map[idx] = String(cString: item.pointee.ifa_name).hasPrefix("en")
                    }
                    cursor = item.pointee.ifa_next
                }
            }
            ethernetIndices = (now, map)
        }
        if let known = ethernetIndices?.map[index] { return known }
        var name = [CChar](repeating: 0, count: Int(IF_NAMESIZE))
        let isEn = if_indextoname(UInt32(index), &name) != nil && String(cString: name).hasPrefix("en")
        ethernetIndices?.map[index] = isEn
        return isEn
    }

    private func battery() -> (Double?, Bool) {
        guard let info = IOPSCopyPowerSourcesInfo()?.takeRetainedValue(),
            let list = IOPSCopyPowerSourcesList(info)?.takeRetainedValue() as? [CFTypeRef]
        else { return (nil, false) }
        for source in list {
            let facts = IOPSGetPowerSourceDescription(info, source)?.takeUnretainedValue() as? [String: Any]
            guard facts?[kIOPSTypeKey] as? String == kIOPSInternalBatteryType,
                let now = facts?[kIOPSCurrentCapacityKey] as? Int, let full = facts?[kIOPSMaxCapacityKey] as? Int, full > 0
            else { continue }
            return (Double(now) / Double(full), facts?[kIOPSIsChargingKey] as? Bool ?? false)
        }
        return (nil, false)
    }

    private func diskSpace(_ now: Double) -> (Double, Double, Double)? {
        let facts = try? URL(fileURLWithPath: "/").resourceValues(forKeys: [.volumeAvailableCapacityKey, .volumeTotalCapacityKey])
        guard let free = facts?.volumeAvailableCapacity, let total = facts?.volumeTotalCapacity else { return nil }
        return (now, Double(free), Double(total))
    }

    /// Your programs that worked hardest since last time. macOS does not let us look at
    /// programs of other users or of the system itself, so they are not in the list.
    private func busiest(_ now: Double) -> [(name: String, share: Double)] {
        var pids = [pid_t](repeating: 0, count: 4096)
        let size = proc_listpids(UInt32(PROC_UID_ONLY), getuid(), &pids, Int32(pids.count * MemoryLayout<pid_t>.size))
        var times: [pid_t: UInt64] = [:]
        for pid in pids.prefix(max(0, Int(size)) / MemoryLayout<pid_t>.size) where pid > 0 {
            var info = proc_taskinfo()
            let wanted = Int32(MemoryLayout<proc_taskinfo>.size)
            if proc_pidinfo(pid, PROC_PIDTASKINFO, 0, &info, wanted) == wanted {
                times[pid] = info.pti_total_user + info.pti_total_system
            }
        }
        defer { lastWork = (now, times) }
        guard let last = lastWork, now > last.at else { return [] }
        var shares: [String: Double] = [:]
        for (pid, time) in times {
            guard let before = last.time[pid], time > before else { continue }
            let share = Double(time - before) * tick / (now - last.at)
            if share >= 0.005 { shares[Self.name(of: pid), default: 0] += share }
        }
        return shares.sorted { $0.value > $1.value }.prefix(4).map { (name: $0.key, share: $0.value) }
    }

    /// "Google Chrome Helper (Renderer)" is just Chrome in a moustache.
    private static func name(of pid: pid_t) -> String {
        var raw = [CChar](repeating: 0, count: 256)
        guard proc_name(pid, &raw, UInt32(raw.count)) > 0 else { return "Unknown" }
        let name = String(cString: raw)
        return name.range(of: " Helper").map { String(name[..<$0.lowerBound]) } ?? name
    }
}
