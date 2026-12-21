#!/usr/bin/env lua
--
-- test_arkime_pcap_rbac.lua -- regression tests for the Arkime PCAP entries in
-- path_role_envs
--
-- Malcolm enforces Arkime PCAP access purely by URI path in nginx: Arkime's own
-- role:pcap_access mapping is commented out in arkime/scripts/docker_entrypoint.sh
-- and users are auto-created with hidePcap=false and disablePcapDownload=false.
-- check_rbac() grants any path that matches no rule, and the general /arkime
-- entry admits every Arkime role, so every viewer route returning packet data
-- has to land on one of the PCAP entries instead. The routes below are taken
-- from the session API section of Arkime's viewer/viewer.js.
--
-- This drives check_rbac() end to end with ROLE_BASED_ACCESS enabled and the
-- role names from config/auth-common.env.example:
--   * a user with only arkime_pcap_access is allowed on every PCAP route
--   * a user with only arkime_read_access (or read/write, hunt, wise) is
--     denied on every PCAP route
--   * a user with only arkime_read_access is still allowed on ordinary Arkime
--     pages and APIs, including session metadata
--
-- Usage (from nginx/lua/):
--   lua test_arkime_pcap_rbac.lua
--
-- Requires lua 5.1+ or luajit and the lrexlib PCRE binding (rex_pcre2 or
-- rex_pcre). Does not require nginx or OpenResty. On Debian or Ubuntu:
--   apt-get install lua5.4 lua-rex-pcre2

local rex
for _, name in ipairs({ "rex_pcre2", "rex_pcre" }) do
    local ok, mod = pcall(require, name)
    if ok then rex = mod break end
end
if not rex then
    io.stderr:write("ERROR: need lrexlib PCRE (rex_pcre2 or rex_pcre).\n")
    os.exit(1)
end

-- ---------------------------------------------------------------------------
-- Stubs: minimum ngx surface needed to load nginx_auth_helpers.lua and run
-- init() and check_rbac() without nginx/OpenResty present. ngx.re is backed by
-- PCRE so the patterns in path_role_envs behave as they do in OpenResty.
-- ---------------------------------------------------------------------------
ngx = {
    unescape_uri = function(s)
        return (s:gsub("%%(%x%x)", function(h)
            return string.char(tonumber(h, 16))
        end))
    end,
    re   = {
        match = function(subject, pattern, opts)
            if subject == nil then return nil end
            local cf = (opts and opts:find("i")) and "i" or nil
            local m = rex.match(subject, pattern, 1, cf)
            return m and { m } or nil
        end,
        find  = function(subject, pattern) return rex.find(subject, pattern) end,
    },
    log  = function() end,
    req  = { set_header = function() end, clear_header = function() end },
    var  = {},
    header = {},
    status = 200,
    INFO  = 6,
    DEBUG = 8,
    WARN  = 4,
    ERR   = 3,
    HTTP_OK                    = 200,
    HTTP_UNAUTHORIZED          = 401,
    HTTP_FORBIDDEN             = 403,
    HTTP_INTERNAL_SERVER_ERROR = 500,
}

package.loaded["cjson.safe"] = {
    encode = function(v) return tostring(v) end,
    decode = function(s) return nil, "stub" end,
}

local script_dir = (debug.getinfo(1, "S").source:match("@?(.*/)" ) or "./")
package.path = script_dir .. "?.lua;" .. package.path

local ok, helpers = pcall(require, "nginx_auth_helpers")
if not ok then
    io.stderr:write("ERROR: could not load nginx_auth_helpers.lua\n")
    io.stderr:write("  " .. tostring(helpers) .. "\n")
    io.stderr:write("Run this script from the nginx/lua/ directory.\n")
    os.exit(1)
end

-- Environment as in config/auth-common.env.example, with RBAC turned on.
local ENV = {
    ROLE_BASED_ACCESS                  = "true",
    ROLE_ADMIN                         = "admin",
    ROLE_READ_ACCESS                   = "read_access",
    ROLE_READ_WRITE_ACCESS             = "read_write_access",
    ROLE_ARKIME_ADMIN                  = "arkime_admin",
    ROLE_ARKIME_READ_ACCESS            = "arkime_read_access",
    ROLE_ARKIME_READ_WRITE_ACCESS      = "arkime_read_write_access",
    ROLE_ARKIME_PCAP_ACCESS            = "arkime_pcap_access",
    ROLE_ARKIME_HUNT_ACCESS            = "arkime_hunt_access",
    ROLE_ARKIME_WISE_READ_ACCESS       = "arkime_wise_read_access",
    ROLE_ARKIME_WISE_READ_WRITE_ACCESS = "arkime_wise_read_write_access",
}
helpers.get_environment_variable = function(name) return ENV[name] end
helpers.init()
if not helpers.is_role_based_access_enabled() then
    io.stderr:write("ERROR: ROLE_BASED_ACCESS did not enable RBAC in the stubbed environment\n")
    os.exit(1)
end

local function rbac(uri, role)
    ngx.var.request_uri = uri
    return helpers.check_rbac({
        preferred_username = "tester",
        realm_access = { roles = { role } },
    })
end

-- ---------------------------------------------------------------------------
-- Test runner
-- ---------------------------------------------------------------------------
local pass, fail = 0, 0

local function expect(label, uri, role, want)
    local got = rbac(uri, role)
    if got == want then
        io.write(string.format("[PASS] %-40s %-30s %s\n", label, role, uri))
        pass = pass + 1
    else
        io.write(string.format("[FAIL] %-40s %-30s %s\n         got %s, want %s\n",
            label, role, uri, tostring(got), tostring(want)))
        fail = fail + 1
    end
end

-- The roles the general /arkime entry admits but the PCAP entries do not. A
-- payload route reachable by any of these is an authorization bypass.
local NON_PCAP_ARKIME_ROLES = {
    "arkime_read_access",
    "arkime_read_write_access",
    "arkime_hunt_access",
    "arkime_wise_read_access",
    "arkime_wise_read_write_access",
}

local function pcap_only(label, uri)
    expect(label, uri, "arkime_pcap_access", ngx.HTTP_OK)
    for _, role in ipairs(NON_PCAP_ARKIME_ROLES) do
        expect(label, uri, role, ngx.HTTP_FORBIDDEN)
    end
end

local function read_ok(label, uri)
    expect(label, uri, "arkime_read_access", ngx.HTTP_OK)
end

-- ---------------------------------------------------------------------------
-- Test cases
-- ---------------------------------------------------------------------------

print("=== routes that were already gated ===")
pcap_only("session packets",          "/arkime/api/session/malcolm/260101-abcDEF/packets?base=hex")
pcap_only("sessions.pcap",            "/arkime/api/sessions.pcap?date=1&expression=ip.src%3D%3D10.0.0.1")
pcap_only("sessions/pcap",            "/arkime/api/sessions/pcap")

print()
print("=== multi-session export ===")
pcap_only("sessions pcapng",          "/arkime/api/sessions.pcapng")
pcap_only("sessions/pcapng",          "/arkime/api/sessions/pcapng")
pcap_only("legacy sessions.pcap",     "/arkime/sessions.pcap/export.pcap")
pcap_only("legacy sessions.pcapng",   "/arkime/sessions.pcapng")
pcap_only("unanchored sessions.pcap", "/arkime/foo/sessions.pcap")

print()
print("=== single session pcap/pcapng from node ===")
pcap_only("node pcap",                "/arkime/api/session/malcolm/260101-abcDEF.pcap")
pcap_only("node pcap slash",          "/arkime/api/session/malcolm/260101-abcDEF/pcap")
pcap_only("node pcap suffix",         "/arkime/api/session/malcolm/260101-abcDEF.pcap.pcap")
pcap_only("node pcapng",              "/arkime/api/session/malcolm/260101-abcDEF.pcapng")
pcap_only("node pcapng slash",        "/arkime/api/session/malcolm/260101-abcDEF/pcapng")
pcap_only("entire pcap",              "/arkime/api/session/entire/malcolm/260101-abcDEF.pcap")
pcap_only("legacy node pcap, no api", "/arkime/session/malcolm/260101-abcDEF.pcap")
pcap_only("node pcap, upper case",    "/ARKIME/API/SESSION/malcolm/260101-abcDEF.PCAP")

print()
print("=== raw packets and packet images ===")
pcap_only("raw packets",              "/arkime/api/session/raw/malcolm/260101-abcDEF?type=src")
pcap_only("raw packets png",          "/arkime/api/session/raw/malcolm/260101-abcDEF.png?type=dst")
pcap_only("legacy raw packets",       "/arkime/malcolm/raw/260101-abcDEF?type=src")
pcap_only("legacy raw, encoded node", "/arkime/mal%2Fcolm/raw/260101-abcDEF")
pcap_only("raw, doubled slashes",     "/arkime//api//session/raw/malcolm/260101-abcDEF")
pcap_only("raw, dot segment",         "/arkime/api/./session/raw/malcolm/260101-abcDEF")

print()
print("=== reassembled bodies and files ===")
pcap_only("session body",             "/arkime/api/session/malcolm/260101-abcDEF/body/http/1/file.bin")
pcap_only("session bodypng",          "/arkime/api/session/malcolm/260101-abcDEF/bodypng/http/1/file.bin")
pcap_only("legacy body",              "/arkime/malcolm/260101-abcDEF/body/http/1/file.bin")
pcap_only("legacy bodypng",           "/arkime/malcolm/260101-abcDEF/bodypng/http/1/file.bin")
pcap_only("node bodyhash",            "/arkime/api/session/malcolm/260101-abcDEF/bodyhash/d41d8cd98f00b204e9800998ecf8427e")
pcap_only("sessions bodyhash",        "/arkime/api/sessions/bodyhash/d41d8cd98f00b204e9800998ecf8427e")
pcap_only("legacy bodyHash",          "/arkime/bodyHash/d41d8cd98f00b204e9800998ecf8427e")

print()
print("=== CyberChef session data ===")
pcap_only("cyberchef session",        "/arkime/cyberchef/malcolm/session/260101-abcDEF?type=src")

print()
print("=== ordinary Arkime routes still admit read-only Arkime users ===")
-- ROLE_ARKIME_READ_ACCESS exists to permit session metadata and the UI. These
-- must not be captured by the PCAP patterns, or the fix breaks the role it is
-- meant to protect. The names here deliberately resemble the payload routes
-- above (sessions.csv next to sessions.pcap, cyberchef.html next to the
-- cyberchef session route, the CyberChef module JS under /arkime/session/).
read_ok("sessions page",              "/arkime/sessions?date=1")
read_ok("sessions api",               "/arkime/api/sessions?date=1")
read_ok("session json",               "/arkime/api/session/260101-abcDEF")
read_ok("session detail",             "/arkime/api/session/malcolm/260101-abcDEF/detail")
read_ok("sessions csv",               "/arkime/api/sessions.csv")
read_ok("spiview",                    "/arkime/api/spiview")
read_ok("spigraph",                   "/arkime/api/spigraph?exp=ip.src")
read_ok("connections",                "/arkime/api/connections")
read_ok("unique",                     "/arkime/api/unique?exp=ip.src")
read_ok("files list",                 "/arkime/api/files")
read_ok("decodings",                  "/arkime/api/sessions/decodings")
read_ok("sessions summary",           "/arkime/api/sessions/summary")
read_ok("fields",                     "/arkime/api/fields")
read_ok("current user",               "/arkime/api/user")
read_ok("static asset",               "/arkime/assets/app.js")
read_ok("vue bundle",                 "/arkime/static/index.js")
read_ok("cyberchef page",             "/arkime/cyberchef.html")
read_ok("cyberchef module",           "/arkime/session/260101-abcDEF/modules/Regex.js")
read_ok("arkime root",                "/arkime/")
read_ok("dashboards pivot",           "/iddash2ark/ip.src==10.0.0.1")

print()
print("=== neighbouring gated routes keep their own roles ===")
expect("hunt list (hunt role)",       "/arkime/api/hunts",            "arkime_hunt_access", ngx.HTTP_OK)
expect("hunt list (read role)",       "/arkime/api/hunts",            "arkime_read_access", ngx.HTTP_FORBIDDEN)
expect("add tags (rw role)",          "/arkime/api/sessions/addtags", "arkime_read_write_access", ngx.HTTP_OK)
expect("add tags (pcap role)",        "/arkime/api/sessions/addtags", "arkime_pcap_access", ngx.HTTP_FORBIDDEN)
expect("remove tags (rw role)",       "/arkime/api/sessions/removetags", "arkime_read_write_access", ngx.HTTP_OK)
expect("esadmin (arkime admin)",      "/arkime/api/esadmin",          "arkime_admin", ngx.HTTP_OK)
expect("esadmin (pcap role)",         "/arkime/api/esadmin",          "arkime_pcap_access", ngx.HTTP_FORBIDDEN)
expect("delete (rw role)",            "/arkime/api/delete",           "arkime_read_write_access", ngx.HTTP_OK)

print()
print("=== generic roles reach PCAP, as the entries list them ===")
expect("pcap (generic read role)",    "/arkime/api/session/raw/malcolm/260101-abcDEF", "read_access", ngx.HTTP_OK)
expect("pcap (generic rw role)",      "/arkime/api/session/raw/malcolm/260101-abcDEF", "read_write_access", ngx.HTTP_OK)
expect("pcap (arkime admin)",         "/arkime/api/sessions.pcap",    "arkime_admin", ngx.HTTP_OK)
expect("pcap (admin)",                "/arkime/api/sessions.pcap",    "admin", ngx.HTTP_OK)

-- ---------------------------------------------------------------------------
io.write(string.format("\n%d passed, %d failed\n", pass, fail))
os.exit(fail == 0 and 0 or 1)
