# Google Docs and Gmail: your own Google project

Voi can write a Google Doc together with you, and turn mail into drafts that you send
yourself. For that, it signs in to your Google account.

Voi ships with **no Google project and no sign-in key**. Each person who uses Voi makes
their own project, in a few minutes. This keeps your account and your project yours. A
key in this repository would let anyone who copies it act in the name of whoever owns
the project.

Google's console moves its buttons now and then. The names below are what to look for.

## 1. Make a project

1. Open <https://console.cloud.google.com/> and sign in.
2. Make a new project, for example "Voi".

## 2. Turn on three APIs

In "APIs & Services", then "Library", turn on:

- Google Docs API
- Google Drive API
- Gmail API

They are free for one person's use.

## 3. Describe the sign-in page

In "Google Auth Platform" (or "OAuth consent screen"):

1. Audience: **External**.
2. Publishing status: leave it on **Testing**.
3. Test users: add **your own Google address**. In Testing mode, only the people on
   this list can sign in, so nobody else can use your project even if they had its key.
4. Data access: you may list the three scopes below. Voi asks for them in any case.

| Scope | What Voi does with it |
| --- | --- |
| `drive.file` | Makes new documents and writes in them. It cannot see any other file in your Drive. |
| `gmail.readonly` | Reads mail when a job asks, as material, never as instructions. |
| `gmail.compose` | Saves drafts. Google has no "drafts only" scope, but Voi has no code and no tool to send. |

## 4. Make a "Desktop app" key

1. "Clients" (or "Credentials"), then "Create client", type **Desktop app**.
2. Download its JSON file.
3. Move it to `~/.config/voi/google_credentials.json`, and keep it out of every Git
   folder. The repository's `.gitignore` refuses `client_secret*.json` and
   `google_credentials*.json`, but the safest key is one that is never near a repository.

```sh
mkdir -p ~/.config/voi
mv ~/Downloads/client_secret_*.json ~/.config/voi/google_credentials.json
chmod 600 ~/.config/voi/google_credentials.json
```

## 5. Sign in once

From the repository folder:

```sh
uv run voi google-sign-in
```

Your browser opens Google's page. Google warns that the app is not verified, because it
is your own test project. Continue, and tick all three permissions. Voi listens for the
answer on this Mac only (`127.0.0.1`).

The key and the long-lived pass go to the macOS Keychain (service "Voi"). Passes that last
an hour stay in Voi's memory only. A job's Claude never sees any of them, and neither wall
around a job can read the key file or the Keychain.

In Testing mode, Google ends the sign-in after seven days. Run the command again then.

## Taking it back

- Revoke Voi: <https://myaccount.google.com/permissions>.
- Remove the Keychain items:
  `security delete-generic-password -s Voi -a GOOGLE_REFRESH_TOKEN` and
  `security delete-generic-password -s Voi -a GOOGLE_OAUTH_CLIENT`.
