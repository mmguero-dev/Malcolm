#!/usr/bin/env lua
--
-- test_arkime_pcap_rbac.lua -- regression tests for the Arkime PCAP entries in
-- path_role_envs
--
-- Arkime serves packet bytes and reconstructed session payload under several
-- different path shapes. check_rbac() grants any path that matches no rule, and
-- the general ^/(arkime|iddash2ark) rule admits every Arkime role, so a payload
-- route that no PCAP pattern matches is reachable by a user who does not hold
-- ROLE_ARKIME_PCAP_ACCESS. Arkime applies no PCAP permission check of its own in
-- this deployment (users are auto-created with hidePcap=false and
-- disablePcapDownload=false, and the role:pcap_access mapping is commented out
-- in arkime/scripts/docker_entrypoint.sh), so these patterns are the only gate.
--
-- This checks that every route returning packet or payload bytes resolves to the
-- PCAP role set, that session metadata routes stay reachable for the read-access
-- roles they exist for, and that the Arkime routes with their own rules are not
-- captured by the PCAP patterns.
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
-- Stubs: minimum ngx surface needed to load nginx_auth_helpers.lua without
-- nginx/OpenResty present. ngx.re.find is backed by PCRE so the patterns in
-- path_role_envs behave as they do in OpenResty.
-- ---------------------------------------------------------------------------
ngx = {
    unescape_uri = function(s)
        return (s:gsub("%%(%x%x)", function(h)
            return string.char(tonumber(h, 16))
        end))
    end,
    re   = {
        match = function() return nil end,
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

local normalize = helpers._normalize_uri_for_rbac
local path_role_envs = helpers._path_role_envs
if not normalize or not path_role_envs then
    io.stderr:write("ERROR: _normalize_uri_for_rbac and _path_role_envs must be exported.\n")
    os.exit(1)
end

-- ---------------------------------------------------------------------------
-- Lookup: the same first-match rule check_rbac() uses, returning the set of
-- role environment variable names allowed for a request URI, or nil when no
-- rule matches (default allow).
-- ---------------------------------------------------------------------------
local function allowed_role_vars(raw_uri)
    local uri = normalize(raw_uri)
    for _, entry in ipairs(path_role_envs) do
        if ngx.re.find(uri, entry.pattern, "jo") then
            local set = {}
            for _, var_name in ipairs(entry.roles) do
                set[var_name] = true
            end
            return set
        end
    end
    return nil
end

-- ---------------------------------------------------------------------------
-- Test runner
-- ---------------------------------------------------------------------------
local pass, fail = 0, 0

local function record(ok, label, input, detail)
    if ok then
        io.write(string.format("[PASS] %-46s  %s\n", label, input))
        pass = pass + 1
    else
        io.write(string.format("[FAIL] %-46s  %s\n         %s\n", label, input, detail))
        fail = fail + 1
    end
end

local function set_to_string(set)
    if not set then return "nil (default allow)" end
    local keys = {}
    for k, _ in pairs(set) do keys[#keys + 1] = k end
    table.sort(keys)
    return "{" .. table.concat(keys, ", ") .. "}"
end

-- The roles that the general /arkime rule admits but the PCAP rules do not.
-- A payload route reachable by any of these is a PCAP authorization bypass.
local NON_PCAP_ARKIME_ROLES = {
    "ROLE_ARKIME_READ_ACCESS",
    "ROLE_ARKIME_READ_WRITE_ACCESS",
    "ROLE_ARKIME_HUNT_ACCESS",
    "ROLE_ARKIME_WISE_READ_ACCESS",
    "ROLE_ARKIME_WISE_READ_WRITE_ACCESS",
}

-- The URI must match a rule, and must not admit any role that lacks PCAP access.
local function gated_on_pcap(label, uri)
    local set = allowed_role_vars(uri)
    if not set then
        return record(false, label, uri, "no rule matched (default allow)")
    end
    if not set["ROLE_ARKIME_PCAP_ACCESS"] then
        return record(false, label, uri,
            "matched a rule without ROLE_ARKIME_PCAP_ACCESS: " .. set_to_string(set))
    end
    local leaked = {}
    for _, r in ipairs(NON_PCAP_ARKIME_ROLES) do
        if set[r] then leaked[#leaked + 1] = r end
    end
    record(#leaked == 0, label, uri,
        "reachable without the PCAP role by: " .. table.concat(leaked, ", "))
end

-- The URI must resolve to the same role set as a reference URI.
local function same_roles_as(label, uri, reference_uri)
    local got = allowed_role_vars(uri)
    local want = allowed_role_vars(reference_uri)
    local same = got ~= nil and want ~= nil
    if same then
        for k, _ in pairs(got) do if not want[k] then same = false end end
        for k, _ in pairs(want) do if not got[k] then same = false end end
    end
    record(same, label, uri,
        "got " .. set_to_string(got) .. ", want " .. set_to_string(want))
end

-- ---------------------------------------------------------------------------
-- Test cases
-- ---------------------------------------------------------------------------

-- Routes returning packet bytes or reconstructed payload. GHSA-wr4f-gf24-5cvj:
-- only the first three of these were covered, and the rest fell through to the
-- general /arkime rule.
print("=== multi-session export (covered before the fix) ===")
gated_on_pcap("sessions.pcap",                 "/arkime/api/sessions.pcap")
gated_on_pcap("sessions/pcap",                 "/arkime/api/sessions/pcap")
gated_on_pcap("sessions.pcap with query",      "/arkime/api/sessions.pcap?date=-1&ids=abc")
gated_on_pcap("session/<node>/<id>/packets",   "/arkime/api/session/node1/3@261219-ABC/packets")

print("")
print("=== per-session PCAP, extension form ===")
gated_on_pcap("<node>/<id>.pcap",              "/arkime/api/session/node1/3@261219-ABC.pcap")
gated_on_pcap("<node>/<id>.pcapng",            "/arkime/api/session/node1/3@261219-ABC.pcapng")
gated_on_pcap("<node>/<id>.pcap with query",   "/arkime/api/session/node1/3@261219-ABC.pcap?base=natural")

print("")
print("=== per-session PCAP, segment form ===")
gated_on_pcap("<node>/<id>/pcap",              "/arkime/api/session/node1/3@261219-ABC/pcap")

print("")
print("=== reassembled payload and whole-session export ===")
gated_on_pcap("session/raw/<node>/<id>",       "/arkime/api/session/raw/node1/3@261219-ABC")
gated_on_pcap("session/raw with query",        "/arkime/api/session/raw/node1/3@261219-ABC?type=src")
gated_on_pcap("session/entire/<node>/<id>",    "/arkime/api/session/entire/node1/3@261219-ABC.pcap")

print("")
print("=== reconstructed files from session payload ===")
gated_on_pcap("<node>/<id>/body/...",          "/arkime/api/session/node1/3@261219-ABC/body/http/1/file.bin")
gated_on_pcap("<node>/<id>/bodyHash/<hash>",   "/arkime/api/session/node1/3@261219-ABC/bodyHash/deadbeef")
gated_on_pcap("sessions/bodyHash/<hash>",      "/arkime/api/sessions/bodyHash/deadbeef")

print("")
print("=== legacy forms without the api/ segment ===")
gated_on_pcap("legacy <node>/<id>.pcap",       "/arkime/session/node1/3@261219-ABC.pcap")
gated_on_pcap("legacy session/raw",            "/arkime/session/raw/node1/3@261219-ABC")
gated_on_pcap("legacy sessions.pcap",          "/arkime/sessions.pcap")
gated_on_pcap("legacy session/<id>/packets",   "/arkime/session/node1/3@261219-ABC/packets")

print("")
print("=== normalization variants (see test_normalize_uri.lua) ===")
gated_on_pcap("uppercase",                     "/ARKIME/API/SESSION/node1/3@abc.PCAP")
gated_on_pcap("doubled slashes",               "//arkime//api//session//node1//3@abc.pcap")
gated_on_pcap("dot segment",                   "/arkime/api/./session/node1/3@abc.pcap")
gated_on_pcap("percent-encoded",               "/arkime/api/session/node1/3@abc%2Epcap")
gated_on_pcap("traversal back into arkime",     "/arkime/api/hunt/../session/node1/3@abc.pcap")

print("")
print("=== session metadata stays reachable for read-access roles ===")
-- ROLE_ARKIME_READ_ACCESS exists to permit these; the PCAP patterns must not
-- capture them, or the fix would break the role it is protecting.
local GENERAL = "/arkime/api/fields"
same_roles_as("session list",                  "/arkime/api/sessions",                       GENERAL)
same_roles_as("session detail",                "/arkime/api/session/node1/3@261219-ABC/detail", GENERAL)
same_roles_as("spigraph",                      "/arkime/api/spigraph",                       GENERAL)
same_roles_as("spiview",                       "/arkime/api/spiview",                        GENERAL)
same_roles_as("connections",                   "/arkime/api/connections",                    GENERAL)
same_roles_as("sessions/csv",                  "/arkime/api/sessions/csv",                   GENERAL)
same_roles_as("arkime root",                   "/arkime/",                                   GENERAL)
same_roles_as("cyberchef module js",           "/arkime/session/node1/3@abc/modules/Regex.js", GENERAL)
same_roles_as("iddash2ark pivot",              "/iddash2ark/ip.src%20%3D%3D%201.2.3.4",      GENERAL)

print("")
print("=== Arkime routes with their own rules keep them ===")
-- These must not be swallowed by the PCAP patterns: addtags is read-write, and
-- hunt/esadmin/delete have narrower role sets of their own.
local function matches_rule_without_pcap(label, uri)
    local set = allowed_role_vars(uri)
    if not set then
        return record(false, label, uri, "no rule matched (default allow)")
    end
    record(not set["ROLE_ARKIME_PCAP_ACCESS"], label, uri,
        "unexpectedly resolved to a PCAP rule: " .. set_to_string(set))
end
matches_rule_without_pcap("sessions/addtags",   "/arkime/api/sessions/addtags")
matches_rule_without_pcap("sessions/removetags", "/arkime/api/sessions/removetags")
matches_rule_without_pcap("hunt",               "/arkime/api/hunt")
matches_rule_without_pcap("esadmin",            "/arkime/api/esadmin")
matches_rule_without_pcap("delete",             "/arkime/api/delete")

-- ---------------------------------------------------------------------------
io.write(string.format("\n%d passed, %d failed\n", pass, fail))
os.exit(fail == 0 and 0 or 1)
