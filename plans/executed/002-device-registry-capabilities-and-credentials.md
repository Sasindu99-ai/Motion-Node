# Plan 002 — Device Registry, Sensor Capabilities, Access Grants & Per-Device Credentials

**Status:** Executed
**Repos:** `Motion-Node-API` (`backend/`), plus planning/SRS docs in `Motion-Node`

## 1. Objective

Implement the device domain and dual-authentication boundary in `Motion-Node-API`:
- Explicit sensor capability catalogue (`SensorType`, `DeviceModel`, `DeviceModelSensor`) and per-unit installed sensors (`Device`, `DeviceSensor`) without assuming every model carries every sensor.
- Unique, revocable, rotatable per-device credentials (`DeviceCredential`) stored only as cryptographic hashes and authenticated via a dedicated `DeviceTokenAuthentication` scheme strictly isolated from human `SessionAuthentication`.
- Independent connectivity (`is_online` computed from `last_heartbeat_at`), acquisition (`idle` / `recording` / `fault`), and synchronization (`idle` / `uploading` / `backlog` / `error`) state tracking via `DeviceStatus` and `POST /api/device/v1/heartbeat/`.
- Server-side queryset authorization enforcing normal-user ownership (`FR-05`), explicit staff/group access grants (`FR-06`, `DeviceAccess`), and audited superadmin administration (`FR-07`, `FR-30`).

## 2. Scope

**In scope (`Motion-Node-API` — `feature/device-registry-and-auth`)**
- New Django app `apps.devices` wired into `INSTALLED_APPS`.
- Domain models & constraints:
  - `SensorType` (canonical sensor catalogue, seeded with initial `imu`, `gnss`, `pressure`, `temperature`, and provisional `humidity` entries).
  - `DeviceModel` and `DeviceModelSensor` (model-level sensor capabilities, optionality, and provisional/nominal rates).
  - `Device` (unique normalized `serial_number`, `device_model`, nullable `owner`, `is_simulated`, `registration_state`, `firmware_version`) and `DeviceSensor` (installed/enabled sensors validated against the device's `DeviceModel`).
  - `DeviceCredential` (`key_id` prefix + SHA-256 `secret_hash`, partial unique constraint enforcing at most one active credential per device, `issued_by`, `created_at`, `last_used_at`, `revoked_at`).
  - `DeviceAccess` (grant to either a `staff` `User` or a Django `Group` via `CheckConstraint`, `permission_level` in `viewer` | `operator` | `manager`, optional `expires_at`, `granted_by`).
  - `DeviceStatus` (`OneToOneField` on `Device` tracking independent acquisition state, sync state, heartbeat timestamp, queue diagnostics, RSSI/battery/supply telemetry, and `sensor_faults`).
- Authentication & authorization:
  - `DeviceTokenAuthentication` (`Authorization: Device <key_id>.<secret>`) using constant-time `hmac.compare_digest`, rejecting suspended/decommissioned devices, and updating `last_used_at`.
  - Device endpoints explicitly set `authentication_classes = [DeviceTokenAuthentication]` (never `SessionAuthentication`); human endpoints retain `SessionAuthentication` (never `DeviceTokenAuthentication`).
  - `scope_devices_for_user(queryset, user)` service enforcing owner / active staff-or-group grant / superadmin visibility, returning `404` on unauthorized detail lookups to prevent enumeration.
- Endpoints:
  - Human API (`/api/v1/`):
    - `GET, POST /api/v1/sensor-types/` and `PATCH /api/v1/sensor-types/{id}/`
    - `GET, POST /api/v1/device-models/` and `GET, PATCH /api/v1/device-models/{id}/`
    - `GET, POST /api/v1/devices/` and `GET, PATCH /api/v1/devices/{id}/`
    - `POST /api/v1/devices/{id}/credentials/rotate/` and `POST /api/v1/devices/{id}/credentials/revoke/`
    - `GET, POST /api/v1/devices/{id}/access-grants/` and `DELETE /api/v1/devices/{id}/access-grants/{grant_id}/`
  - Device API (`/api/device/v1/`):
    - `POST /api/device/v1/heartbeat/` (updates `DeviceStatus`, enforces serial match, rejects forbidden Wi-Fi credential fields, throttled)
    - `GET /api/device/v1/config/` (returns enabled `DeviceSensor` profile & heartbeat interval setting)
- Regenerated `backend/schema.yml` and comprehensive unit/API/security tests (`tests/test_devices_and_credentials.py`).

**Out of scope** (later plans)
- `RecordingSession`, `TelemetryBatch`, typed sample tables (`ImuSample`, `GnssFix`, `EnvironmentalSample`), and `/api/device/v1/telemetry/batches/` (Plan 003).
- Docker Python simulator process (Plan 004).
- Frontend device list/detail & admin device-registration UI (Plan 005 — keeps this backend domain slice focused and reviewable).

## 3. Issues & Branches

| No. | Issue title | Repo | Parent | Priority | Size | Branch |
|---|---|---|---|---|---|---|
| 6. | Device models, sensor capabilities, device registry, access grants, and per-device credentials | `Motion-Node-API` | — | Critical | L | `feature/device-registry-and-auth` |

## 4. SRS Traceability

| Requirement | Satisfied by |
|---|---|
| FR-03 (admin registers device with unique serial & model) | `POST /api/v1/devices/` (`IsSuperAdmin`), unique normalized `Device.serial_number` |
| FR-04 (model capabilities vs installed device sensors) | `SensorType` + `DeviceModelSensor` vs `DeviceSensor` validated against model capabilities |
| FR-05 (normal user sees only assigned/owned devices) | `scope_devices_for_user` restricts `role="user"` to `owner=user` (`404` otherwise) |
| FR-06 (staff limited to explicitly granted devices & permissions) | `DeviceAccess` (per-staff user or clearance `Group`, non-expired, permission level) |
| FR-07 (superadmin views/administers all devices with audit) | `IsSuperAdmin` management endpoints + `record_audit_event` on every mutation |
| FR-11 (device authenticates using unique device credential) | `DeviceCredential` + `DeviceTokenAuthentication` (`Authorization: Device <key_id>.<secret>`) |
| FR-12 (periodic heartbeat/status & diagnostics) | `POST /api/device/v1/heartbeat/` updating `DeviceStatus` |
| FR-30 (new — credential rotation/revocation & staff grants audited) | `/credentials/{rotate,revoke}/`, `/access-grants/`, `AuditLog` entries without secret leakage |
| NFR-02 (unique, revocable per-device credentials separate from user auth) | Disjoint `authentication_classes` on `/api/v1/` vs `/api/device/v1/`; instant revocation |
| NFR-03 (Wi-Fi passwords never transmitted/stored) | Serializer/validator explicitly rejects Wi-Fi SSID/password fields on device payloads |
| NFR-05 (server-side authorization on every device resource) | Queryset scoping + object permission checks in services/views |
| NFR-08 (expose diagnostics for sensor/upload failures & disconnection) | `DeviceStatus.sensor_faults`, `last_sync_error`, `sync_state`, computed `is_online` |
| NFR-09 (extensible device models & sensor combinations) | Data-driven `SensorType` / `DeviceModelSensor` / `DeviceSensor` tables |
| NFR-21 (new — hashed device credentials & serial binding) | SHA-256 + `hmac.compare_digest` over 256-bit random secret; `device_serial` match check |

## 5. Decisions

Recommended defaults below — confirm or adjust before execution.

| ID | Decision | Recommended default | Why |
|---|---|---|---|
| D-01 | Device credential format & hashing | **`Authorization: Device mnk_<16hex>.<43char_secret>`**, storing `key_id` (indexed) + **SHA-256 hash** of the 256-bit random secret (`hmac.compare_digest`), raw token returned **once** | High-entropy (256-bit) machine tokens cannot be brute-forced; SHA-256 avoids 200–300 ms PBKDF2 CPU cost on 1-second telemetry batches while protecting tokens if the DB is ever dumped. Distinct `Device` auth scheme prevents confusion with human auth. |
| D-02 | Active credentials per device | **One active credential at a time** (partial unique index where `revoked_at IS NULL`); `POST /devices/` issues initial token; `rotate/` atomically revokes old and returns new token | Simplest safe lifecycle for ESP32 NVS provisioning and instant revocation (`revoke/`). |
| D-03 | Device ownership & claiming (`TBD-06`) | **Superadmin assigns/transfers `owner`** at registration or via `PATCH /api/v1/devices/{id}/` (`owner` nullable for unassigned lab stock) | Matches university lab inventory control without inventing an unconfirmed public self-claiming code flow. |
| D-04 | Staff clearance model (`TBD-07`) | `DeviceAccess` supports granting to **either an individual `staff` user OR a Django `Group`** (`viewer` / `operator` / `manager`, optional `expires_at`) | Supports direct per-device staff grants immediately and group-based supervisor clearance tiers without future schema changes. |
| D-05 | Normal user visibility (`FR-05`) | `role="user"` sees **only devices where `owner == user`**; `DeviceAccess` user grants require target `user.role == "staff"` | Literally enforces `FR-05` ("only devices assigned to their account") and `FR-06` ("Staff access limited to explicitly granted devices"). |
| D-06 | Online status calculation | **Computed property** (`now - last_heartbeat_at <= DEVICE_ONLINE_TIMEOUT_SECONDS`, default `45s`, env-configurable) — never a stored boolean | A device that loses power or Wi-Fi automatically transitions to `is_online: false` without requiring a background cron job. |
| D-07 | Seeded sensor catalogue | Seed canonical `SensorType` rows (`imu`, `gnss`, `pressure`, `temperature`, plus `humidity` with `is_provisional=True`) in a data migration | Gives consistent canonical sensor codes across API, simulator (Plan 004), and firmware (Plan 008) while keeping the catalogue extensible via API. |

## 6. Preconditions

- Plan 001 merged to `dev` (`accounts.User`, `UserRole`, `AuditLog`, `IsSuperAdmin` available — confirmed).
- Remote branch `origin/feature/device-registry-and-auth` exists in `Motion-Node-API` from latest `dev` (`1cab3c7` — confirmed).

## 7. Implementation Steps (`Motion-Node-API` — `feature/device-registry-and-auth`)

1. **Settings & app wiring:**
   - Create `apps/devices/` (`__init__.py`, `apps.py`, `models.py`, `admin.py`, `authentication.py`, `permissions.py`, `serializers.py`, `views.py`, `urls.py`, `device_urls.py`, `services/`).
   - Add `"apps.devices"` to `INSTALLED_APPS` in `config/settings/base.py`.
   - Add `DEVICE_ONLINE_TIMEOUT_SECONDS = env.int("DEVICE_ONLINE_TIMEOUT_SECONDS", default=45)` and `DEVICE_HEARTBEAT_INTERVAL_SECONDS = env.int("DEVICE_HEARTBEAT_INTERVAL_SECONDS", default=15)` to `base.py` and `.env.example`.
   - Add throttle rate `"device_heartbeat": env("DEVICE_HEARTBEAT_THROTTLE_RATE", default="120/min")` to `REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]`.
   - Mount `path("api/v1/", include("apps.devices.urls"))` and `path("api/device/v1/", include("apps.devices.device_urls"))` in `config/urls.py`.

2. **Models & migrations (`apps/devices/models.py`):**
   - `SensorCategory`: `MOTION = "motion"`, `GNSS = "gnss"`, `ENVIRONMENT = "environment"`, `POWER = "power"`, `OTHER = "other"`.
   - `SensorType`: `code` (SlugField unique, e.g. `imu`), `name`, `category`, `default_unit`, `description`, `is_provisional` (bool), `created_at`. `Meta.ordering = ["code"]`.
   - `DeviceModel`: `code` (SlugField/CharField unique, uppercase/normalized), `name`, `hardware_revision`, `min_firmware_version`, `description`, `is_active` (default `True`), `created_at`. `Meta.ordering = ["code"]`.
   - `DeviceModelSensor`: `device_model` FK, `sensor_type` FK, `is_optional` (bool default `False`), `nominal_rate_hz` (DecimalField/FloatField nullable, validated `> 0`), `unit`, `notes`. `UniqueConstraint(fields=["device_model", "sensor_type"])`.
   - `RegistrationState`: `PROVISIONED = "provisioned"`, `ACTIVE = "active"`, `SUSPENDED = "suspended"`, `DECOMMISSIONED = "decommissioned"`.
   - `Device`: `serial_number` (CharField max 64, unique, normalized uppercase trimmed e.g. `MN-0001`), `name`, `device_model` (FK `PROTECT`), `owner` (FK `accounts.User`, `SET_NULL`, null/blank), `is_simulated` (bool default `False`), `registration_state` (default `ACTIVE`, indexed), `firmware_version` (blank), `created_at`, `updated_at`. `Meta.ordering = ["serial_number"]`.
   - `DeviceSensor`: `device` FK (`CASCADE`), `sensor_type` FK (`PROTECT`), `channel` (CharField max 32, default `"default"`), `unit`, `configured_rate_hz` (FloatField nullable, `> 0`), `is_enabled` (bool default `True`). `UniqueConstraint(fields=["device", "sensor_type", "channel"])`.
   - `DeviceCredential`: `device` FK (`CASCADE`), `key_id` (CharField max 40, unique, indexed), `secret_hash` (CharField max 64), `label` (CharField max 64, blank), `issued_by` (FK `User`, `SET_NULL`, null), `created_at`, `last_used_at` (nullable), `revoked_at` (nullable). Partial `UniqueConstraint(fields=["device"], condition=Q(revoked_at__isnull=True), name="uniq_active_credential_per_device")`.
   - `AccessPermissionLevel`: `VIEWER = "viewer"`, `OPERATOR = "operator"`, `MANAGER = "manager"`.
   - `DeviceAccess`: `device` FK (`CASCADE`), `user` (FK `User`, `CASCADE`, null/blank), `group` (FK `auth.Group`, `CASCADE`, null/blank), `permission_level` (default `VIEWER`), `granted_by` (FK `User`, `SET_NULL`, null), `expires_at` (nullable, indexed), `created_at`. `CheckConstraint` requiring `(user IS NOT NULL AND group IS NULL) OR (user IS NULL AND group IS NOT NULL)`, plus unique constraints for `(device, user)` and `(device, group)`.
   - `AcquisitionState` (`idle`, `recording`, `fault`), `SyncState` (`idle`, `uploading`, `backlog`, `error`), `SupplySource` (`unknown`, `battery`, `external`, `charging`).
   - `DeviceStatus`: `device` (`OneToOneField`, `CASCADE`, `related_name="status"`), `last_heartbeat_at` (nullable, indexed), `acquisition_state` (default `idle`), `active_session_id` (UUIDField nullable), `sync_state` (default `idle`), `queued_batches` (PositiveIntegerField default `0`), `oldest_queued_at` (nullable), `last_upload_at` (nullable), `last_sync_error` (CharField max 500, blank), `rssi_dbm` (SmallIntegerField nullable), `battery_mv` (PositiveIntegerField nullable), `battery_pct` (FloatField nullable), `supply_source` (default `unknown`), `sensor_faults` (JSONField default `list`), `updated_at`. Helper property `is_online` comparing `last_heartbeat_at` against `settings.DEVICE_ONLINE_TIMEOUT_SECONDS`.
   - Migration `0001_initial.py` + `0002_seed_canonical_sensor_types.py` seeding `imu`, `gnss`, `pressure`, `temperature`, and provisional `humidity`.

3. **Device authentication (`apps/devices/authentication.py`):**
   - `DevicePrincipal`: lightweight authenticated principal wrapping `device` and `credential` with `is_authenticated = True` (explicitly **not** an `accounts.User` instance so `isinstance(request.user, User)` is always `False` on device requests!).
   - `DeviceTokenAuthentication(BaseAuthentication)` + `drf-spectacular` `OpenApiAuthenticationExtension`:
     - Parses `Authorization: Device <key_id>.<secret>`.
     - Looks up active (`revoked_at__isnull=True`) `DeviceCredential` with `select_related("device", "device__status", "device__device_model")` by `key_id`.
     - Computes `hashlib.sha256(secret.encode("utf-8")).hexdigest()` and checks `hmac.compare_digest`.
     - Rejects if missing/invalid (`401 AuthenticationFailed`) or if `device.registration_state != RegistrationState.ACTIVE` (`403 PermissionDenied("Device is not active.")`).
     - Updates `credential.last_used_at` and returns `(DevicePrincipal(device, credential), credential)`.

4. **Services (`apps/devices/services/`):**
   - `credentials.py`: `issue_device_credential(*, device, actor, label="", request=None) -> tuple[DeviceCredential, str]` (atomically revokes any prior active credential, generates `key_id = f"mnk_{secrets.token_hex(8)}"` and `secret = secrets.token_urlsafe(32)`, stores SHA-256 hash, logs `device.credential_issued` with `key_id` only, returns `(cred, f"{key_id}.{secret}")`), and `revoke_active_credential(*, device, actor, request=None) -> bool`.
   - `authorization.py`:
     - `scope_devices_for_user(queryset, user) -> QuerySet[Device]`:
       - unauthenticated / inactive -> `queryset.none()`
       - `superadmin` -> `queryset`
       - `user` -> `queryset.filter(owner=user)`
       - `staff` -> `queryset.filter(Q(owner=user) | Q(access_grants__user=user, ...non-expired...) | Q(access_grants__group__in=user.groups.all(), ...non-expired...)).distinct()`
     - `can_edit_device_metadata(user, device) -> bool` (`superadmin`, `owner`, or active `MANAGER` grant).
   - `registry.py`:
     - `create_device_model(...)`, `update_device_model(...)` (with nested capability sync & audit log).
     - `register_device(*, actor, serial_number, name, device_model, owner=None, is_simulated=False, auto_populate_sensors=True, installed_sensors=None, request=None) -> tuple[Device, str]`: validates sensors belong to `device_model` capabilities, creates `Device` + `DeviceStatus` + `DeviceSensor` rows + initial `DeviceCredential`, logs `device.registered`.
     - `update_device(...)`: updates owner/state/name/sensors (owner/state/sensors restricted to `superadmin`), revokes active session/blocks auth when `registration_state` moves away from `ACTIVE`, logs `device.updated`.
     - `create_access_grant(...)` & `revoke_access_grant(...)`: validates target user has `role == UserRole.STAFF` when `user` is specified, creates/deletes `DeviceAccess`, logs `device.access_granted` / `device.access_revoked`.
   - `heartbeat.py`:
     - `process_device_heartbeat(*, device, payload) -> DeviceStatus`: verifies `device_serial` (if supplied) matches `device.serial_number`, updates `DeviceStatus` and `Device.firmware_version` in `transaction.atomic()`, returns updated `DeviceStatus`.

5. **Serializers, Views & Schema (`apps/devices/`):**
   - Explicit DRF serializers for catalogue, models, devices (list/detail/create/update), one-time credential token response, access grants, heartbeat request (including explicit check rejecting any key matching `wifi_password`, `wifi_ssid`, `ssid`, `psk`, `passphrase`), and device config response.
   - DRF class-based views with `@extend_schema` tags (`Devices`, `Device Catalogue`, `Device Ingestion`).
   - Export updated `backend/schema.yml`.

6. **Tests (`backend/tests/test_devices_and_credentials.py`):**
   - Catalogue & capability validation: cannot attach an unsupported `SensorType` to a `Device` whose `DeviceModel` lacks that capability; optional sensors can be omitted cleanly.
   - Credential security: raw token returned once on registration/rotation; DB stores only SHA-256 hash (raw secret absent from DB and `AuditLog`); old token rejected immediately after rotation or revocation; suspended device rejected (`403`).
   - Auth boundary separation: human session cookie rejected (`401`/`403`) on `/api/device/v1/heartbeat/` and `/api/device/v1/config/`; device `Authorization: Device ...` token rejected (`401`/`403`) on `/api/v1/devices/` and `/api/v1/auth/me/`.
   - Cross-device spoofing guard: device `MN-0001` sending `{"device_serial": "MN-0002"}` to `/api/device/v1/heartbeat/` receives `403`.
   - Wi-Fi credential leak guard (`NFR-03`): heartbeat payload containing `wifi_password` or `psk` rejected with `400`.
   - Independent state dimensions & online timeout: heartbeat updates `acquisition_state`, `sync_state`, `queued_batches`, `sensor_faults`; `is_online` is `True` right after heartbeat and `False` when `last_heartbeat_at` is older than `DEVICE_ONLINE_TIMEOUT_SECONDS`, while `acquisition_state` and `sync_state` remain distinct.
   - Role & grant scoping:
     - `User A` sees only devices owned by `User A`; requesting `User B`'s device returns `404`.
     - `Staff` sees `0` ungranted devices, sees device granted directly or via a Django `Group`, and loses visibility immediately once `expires_at` passes or grant is deleted (`404`).
     - Rejects creating a user-targeted `DeviceAccess` grant for a non-`staff` account (`400`).
     - `Superadmin` sees and manages all devices, with `AuditLog` entries created for registration, rotation, revocation, and grants.

## 8. Quality Gate (must be observed green)

- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run mypy .`
- `uv run python manage.py makemigrations --check --dry-run`
- `uv run pytest` *(requires PostgreSQL running via `docker compose up -d db`)*
- `uv run python manage.py spectacular --file schema.yml --fail-on-warn`
- `uv run python manage.py check --deploy --fail-level WARNING` (with `prod` settings)
