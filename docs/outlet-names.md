# Cloud outlet names: first implementation slice

This candidate adds the Android app's cloud outlet aliases to the existing MQTT
integration. The mapping is enabled only for the observed SF-GGS-PS5 (`deviceType: 5`)
and outlets O1–O5. Other models need their own evidence before enabling it.

## Behavior

- A successful login reads the cloud aliases and saves them in the config entry.
- Existing entries get an explicit **Refresh outlet names** configuration button.
- Five configuration text entities edit the aliases. A write sends only the selected
  `chapN` field, then reads the aliases again. Only the returned value is displayed;
  an unconfirmed write raises an error. The cloud may still have applied a write
  whose readback failed; refresh before retrying.
- Switch display names follow the cloud aliases. Existing entity IDs and unique IDs
  stay intact. A user's explicit local entity-name override takes precedence.
- Restart uses cached aliases and does not open a REST session. There is no REST
  polling. MQTT operation remains independent of REST authentication.
- A rejected REST token requests reauthentication only after an explicit alias
  action. It does not stop an already working MQTT connection. Reauthentication
  fetches fresh aliases when available and retains the cache on a failed read.
- Diagnostics redact the aliases along with credentials and device data.

The text UI accepts nonblank names up to Home Assistant's 255-character state limit.
The backend's actual name-length limit has not been established; a backend rejection
is reported rather than silently trimming the name. Clearing a name is not included
in this first slice.

## Observed REST operations

Both operations are POST requests under `https://api.spider-farmer.com/api/android/`:

| Path | Decoded request | Successful decoded data |
| --- | --- | --- |
| `udm/getSocketCustomizeName/v2` | `deviceType: 5`, `deviceSerialnum` | Object containing `chap1`–`chap5` aliases; later channels may be null |
| `udm/setSocketCustomizeName/v2` | Same device identity, plus one `chapN` string | `null`; a subsequent read is needed to verify the alias |

HTTP 200 alone does not establish success: the decoded envelope must have
`code: "000"`. The observed token-replaced response is `code: "102"`.
The existing REST client's AES-CBC/PKCS7/Base64 transport is required; sending the
decoded JSON directly is not the wire protocol. No new MQTT write is used for aliases.

## Validation and live acceptance

Run the repository's existing checks:

```sh
ruff check .
ruff format --check .
pytest tests tests_ha
```

New tests use synthetic devices and an in-memory broker. They cover the request
shape, partial Unicode writes, parsing, invalid names/channels, authentication
errors, readback confirmation, restore, registry identity and local overrides,
cache persistence, redacted diagnostics and independent MQTT operation.
They do not prove a real cloud round trip or physical hardware behavior.

For a live acceptance test, first back up the installed integration and compare it
with this candidate to preserve any local changes. Install the files and restart
Home Assistant; reloading a config entry alone does not reload Python modules.
Read and save all aliases, change one alias, refresh and verify it, then restore the
original in a finally step and compare every alias again. Record entity IDs and
observe outlet states, but do not send power commands. If the existing token is
rejected, use the normal email-code reauthentication flow. Another app login may
replace the REST session, so app coexistence requires separate verification.

The handoff report records whether this live acceptance was actually completed.
Do not infer it from passing synthetic tests or previously observed app traffic.

### Observed live result, 2026-11-16

The isolated Home Assistant 2026.11.1 container passed this procedure against a real
SF-GGS-PS5 with firmware 3.14: five aliases were freshly read, outlet 1 was renamed
and confirmed by another cloud read, then every original alias was restored and
compared. Switch and text entity IDs stayed stable. Cached names and switch IDs
survived a container restart. A real diagnostics download omitted the known account
credentials, device identifiers and aliases. No outlet-power service was called.
App coexistence, other models and physical power commands were not part of this test.
