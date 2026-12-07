---
type: knowledge
summary: "Map of the owner's password manager groups and entry names (never values): what goes where, the required entry template, and how an LLM asks the owner to save a key."
---
# 07 Password manager map

The owner's passwords and API keys live in a password manager (for example KeePassXC) outside the vault. This note is the **map of it: group and entry names only, never a value**. Every LLM reads it before asking the owner for a key. LLMs never open the database.

## 1. Groups
Write the owner's real tree here at setup (ask them to read it out from the app). Starter shape:

```
(root)
├── accounts                       personal logins (email, banks, shops, AI subscriptions)
├── test keys - public data only   free keys that only read public data and spend nothing
├── Server                         one subgroup per server (SSH, panel, server-only tokens)
└── projects                       one subgroup per project or shared tool that needs keys
```

## 2. Known entries (names only)

| Group | Entry title | ENV | Used by | Source |
|---|---|---|---|---|
| --- | --- | --- | --- | --- |

`Source`: `owner` once the owner confirmed it is saved.

## 3. Naming and the required entry template
- Title: `<Service> <kind> - <who uses it>`, e.g. `Gemini API key - video skill`. One key per project, so each can be capped and revoked alone.
- Every proposed entry lists **every** field below, in a copy box. A field that does not apply is `---`, never blank.

```
Group:     projects › <project>
Title:     <Service> <kind> - <who uses it>
Username:  ---
Value:     (owner types it into the password field in the app only)
URL:       <provider page where the key is made>
Notes:     Purpose: <what it does>. Project: <project>. Used in: <file / env file / tool settings>. Limits: <cap or plan>.
Expires:   ---
Tags:      <project>
ENV:       <VARIABLE_NAME the code reads>
```

## 4. Where does a new key go?
1. Personal login → `accounts`. 2. Free, public data only → `test keys - public data only`. 3. The server itself → `Server › <server>`. 4. One project's code → `projects › <project>`. 5. Fits nothing → propose a new subgroup; the owner creates it.

## 5. How an LLM asks for a key
1. Read this map. 2. Give the owner the full entry template above, every field filled. Never ask for the value or take it in chat. 3. Wait for the owner's "saved". 4. In the same turn add the row to section 2 (names only) and any new group to section 1, and log the change.
