// The phone line to Python: a private Unix socket with very simple messages.
//
// Every message is: 4 bytes length (big-endian), 1 byte kind, then the content.
// Kind "J" is a JSON object, kind "A" is raw audio (16 kHz, 16-bit, mono) and kind "I" is
// part of a picture.
//
// If the line drops, the app quits. No Python, no ears. That is a feature: the
// microphone can never outlive the program that asked for it.

import Foundation

enum Kind: UInt8 {
    case json = 0x4A
    case audio = 0x41
    case image = 0x49
}

let maximumMessage = 64 * 1024

/// Takes bytes as they arrive and hands back whole messages.
struct Unpacker {
    private var buffer: [UInt8] = []

    /// Returns nil if the other side is talking nonsense. Hang up in that case.
    mutating func feed(_ data: Data) -> [(Kind, Data)]? {
        buffer.append(contentsOf: data)
        var messages: [(Kind, Data)] = []
        // A place marker moves along, and what was read is thrown away once at the end.
        var place = 0
        while buffer.count - place >= 5 {
            let length = buffer[place..<place + 4].reduce(0) { $0 << 8 | Int($1) }
            guard length <= maximumMessage, let kind = Kind(rawValue: buffer[place + 4]) else { return nil }
            guard buffer.count - place >= 5 + length else { break }
            messages.append((kind, Data(buffer[place + 5..<place + 5 + length])))
            place += 5 + length
        }
        buffer.removeFirst(place)
        return messages
    }
}

/// Cuts data into pieces without copying what is left over and over.
func pieces(of data: Data, size: Int) -> [Data] {
    stride(from: 0, to: data.count, by: size).map { start in
        data.subdata(in: data.startIndex + start..<data.startIndex + min(start + size, data.count))
    }
}

/// Ends the app from any thread, at once. The polite `exit` runs clean-up code while the
/// sound and window threads are still working, and that can crash.
func quit() -> Never { _exit(0) }

func pack(_ kind: Kind, _ content: Data) -> Data {
    let length = UInt32(content.count).bigEndian
    return withUnsafeBytes(of: length) { Data($0) } + [kind.rawValue] + content
}

final class Wire: @unchecked Sendable {
    private let descriptor: Int32
    private let writing = DispatchQueue(label: "voi.wire.write")

    /// Connects, or returns nil if nobody is listening or it is not our own user.
    init?(path: String) {
        descriptor = socket(AF_UNIX, SOCK_STREAM, 0)
        var address = sockaddr_un()
        address.sun_family = sa_family_t(AF_UNIX)
        let bytes = Array(path.utf8CString)
        guard descriptor >= 0, bytes.count <= MemoryLayout.size(ofValue: address.sun_path) else {
            return nil
        }
        withUnsafeMutableBytes(of: &address.sun_path) { $0.copyBytes(from: bytes.map { UInt8(bitPattern: $0) }) }
        let size = socklen_t(MemoryLayout<sockaddr_un>.size)
        let connected = withUnsafePointer(to: &address) {
            $0.withMemoryRebound(to: sockaddr.self, capacity: 1) { connect(descriptor, $0, size) }
        }
        var user = uid_t()
        var group = gid_t()
        guard connected == 0, getpeereid(descriptor, &user, &group) == 0, user == getuid() else {
            close(descriptor)
            return nil
        }
        var on: Int32 = 1
        setsockopt(descriptor, SOL_SOCKET, SO_NOSIGPIPE, &on, socklen_t(MemoryLayout<Int32>.size))
        // A stuck Python must not collect minutes of audio in here.
        var patience = timeval(tv_sec: 5, tv_usec: 0)
        setsockopt(descriptor, SOL_SOCKET, SO_SNDTIMEO, &patience, socklen_t(MemoryLayout<timeval>.size))
    }

    func send(_ object: [String: Any]) {
        // Without this question, a number like "not a number" would crash the app.
        guard JSONSerialization.isValidJSONObject(object), let data = try? JSONSerialization.data(withJSONObject: object),
            data.count <= maximumMessage
        else { return }
        send(.json, data)
    }

    func send(audio: Data) {
        // Pieces of one second at most, well below the message limit.
        for piece in pieces(of: audio, size: 32_000) { send(.audio, piece) }
    }

    func send(picture: Data) {
        for piece in pieces(of: picture, size: 60_000) { send(.image, piece) }
    }

    private func send(_ kind: Kind, _ content: Data) {
        let message = pack(kind, content)
        writing.async { [descriptor] in
            message.withUnsafeBytes { bytes in
                var done = 0
                while done < bytes.count {
                    let sent = write(descriptor, bytes.baseAddress! + done, bytes.count - done)
                    if sent < 0 && errno == EINTR { continue }  // Interrupted, not broken.
                    guard sent > 0 else { quit() }
                    done += sent
                }
            }
        }
    }

    /// Reads until the line drops or goes silent for ten seconds, then quits the app.
    /// `handle` must never wait for anything: while it does, nobody reads.
    func listen(_ handle: @escaping ([String: Any]) -> Void) {
        Thread.detachNewThread { [descriptor] in
            var patience = timeval(tv_sec: 10, tv_usec: 0)
            setsockopt(descriptor, SOL_SOCKET, SO_RCVTIMEO, &patience, socklen_t(MemoryLayout<timeval>.size))
            var unpacker = Unpacker()
            var chunk = [UInt8](repeating: 0, count: 16_384)
            while true {
                let count = read(descriptor, &chunk, chunk.count)
                if count < 0 && errno == EINTR { continue }
                guard count > 0, let messages = unpacker.feed(Data(chunk[0..<count])) else { quit() }
                for (kind, content) in messages where kind == .json {
                    guard let object = try? JSONSerialization.jsonObject(with: content) as? [String: Any]
                    else { quit() }
                    handle(object)
                }
            }
        }
    }
}
