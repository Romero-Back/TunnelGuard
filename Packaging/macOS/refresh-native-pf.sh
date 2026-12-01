#!/bin/sh
# TunnelGuard VPN profile v1
set -eu

profile=$1
test "$(/usr/bin/id -u)" = 0
anchor=com.apple/app.tunnelguard.claude
token_file=/var/run/tunnelguard-claude.pf-token
interfaces=$(/sbin/ifconfig -v) || interfaces=
stats=$(/usr/sbin/netstat -anv -p kctl 2>/dev/null) || stats=
controls=$(printf '%s\n' "$stats" | /usr/bin/awk '
    NF == 19 && $1 == "kctl" && $NF == "com.apple.net.utun_control" &&
        $(NF-2) ~ /^[1-9][0-9]*$/ && $(NF-2) <= 1000 { print $(NF-2), $8 }
')
owners=$(printf '%s\n' "$controls" | /usr/bin/awk '
    NF == 2 { count[$1]++; owner[$1]=$2 }
    END {
        for (unit in owner) {
            if (count[unit] != 1 || owner[unit] !~ /^(ThroneCore|Happ|happd|xray|sing-box):[1-9][0-9]*$/) continue
            pid=owner[unit]
            sub(/^[^:]*:/, "", pid)
            cmd="/bin/ps -p " pid " -o comm= 2>/dev/null"
            path=""
            read=(cmd | getline path)
            status=close(cmd)
            if (read != 1 || status != 0) continue
            sub(/^[ \t]+/, "", path)
            sub(/[ \t]+$/, "", path)
            if (path == "/Applications/Throne.app/Contents/MacOS/ThroneCore") print "utun" (unit-1), "Throne"
            if (path ~ /^\/Applications\/Happ\.app\/Contents\/MacOS\/(Happ|happd|core\/xray|tun\/sing-box)$/)
                print "utun" (unit-1), "Happ"
        }
    }
')
iface=$(printf '%s\n' "$interfaces" | TUNNELGUARD_VPN_PROFILE="$profile" TUNNELGUARD_TUN_OWNERS="$owners" /usr/bin/awk '
    function add(name, label) {
        if (!((name SUBSEP label) in seen)) {
            seen[name,label]=1
            labels[name]++
            if (label == ENVIRON["TUNNELGUARD_VPN_PROFILE"]) {
                chosen=name
                matches++
            }
        }
    }
    /^$/ || /^[^ \t]/ { name="" }
    /^utun[0-9][0-9]?[0-9]?: flags=[0-9a-f]+<UP[,>]/ { name=$1; sub(/:$/, "", name); active[name]=1 }
    name != "" && /^[ \t]+agent domain:NetworkExtension type:VPN([ \t]|$)/ {
        if (match($0, /[ \t]desc:"VPN: [^"]*"([ \t]|$)/)) {
            label=substr($0, RSTART+12, RLENGTH-12)
            sub(/"[ \t]?$/, "", label)
            add(name, label)
        }
    }
    END {
        count=split(ENVIRON["TUNNELGUARD_TUN_OWNERS"], owners, "\n")
        for (i=1; i<=count; i++) {
            if (split(owners[i], fields, " ") == 2 && fields[1] in active) add(fields[1], fields[2])
        }
        if (matches == 1 && labels[chosen] == 1) print chosen
    }
')

if [ "${2-}" = --check-profile ]; then
    test -n "$iface"
    exit
fi

gid=$(/usr/bin/dscl . -read /Groups/tunnelguard_claude PrimaryGroupID | /usr/bin/awk '{print $2}')
case "$gid" in ''|*[!0-9]*) exit 1;; esac
# Amend only the child ruleset. Never reload the system's root ruleset.
/sbin/pfctl -s rules 2>/dev/null | /usr/bin/grep -Fxq 'anchor "com.apple/*" all'
rules() {
    case "$iface" in
        utun[0-9]|utun[0-9][0-9]|utun[0-9][0-9][0-9])
            printf 'pass out quick on %s inet proto { tcp, udp } all group = %s no state\n' "$iface" "$gid"
            ;;
    esac
    printf 'block drop out quick proto { tcp, udp } all group = %s\n' "$gid"
}

desired=$(rules | /sbin/pfctl -n -v -a "$anchor" -f - 2>/dev/null)
test -n "$desired"
if [ "$desired" != "$(/sbin/pfctl -a "$anchor" -s rules 2>/dev/null)" ]; then
    rules | /sbin/pfctl -a "$anchor" -f - >/dev/null 2>&1
fi

# Expose only client names and interface identities to the unprivileged launcher.
(
    boot=$(/usr/sbin/sysctl -n kern.bootsessionuuid) || exit 1
    stage=$(/usr/bin/mktemp /var/run/tunnelguard-vpn-owners.XXXXXX) || exit 1
    trap '/bin/rm -f "$stage"' EXIT
    {
        printf '%s\n' "$boot"
        printf '%s\n' "$interfaces" | TUNNELGUARD_TUN_OWNERS="$owners" /usr/bin/awk '
            BEGIN {
                count=split(ENVIRON["TUNNELGUARD_TUN_OWNERS"], owners, "\n")
                for (i=1; i<=count; i++)
                    if (split(owners[i], fields, " ") == 2) labels[fields[1]]=fields[2]
            }
            /^[^ \t]/ { name="" }
            /^utun[0-9][0-9]?[0-9]?: flags=[0-9a-f]+<UP[,>]/ && $(NF-1)=="index" && $NF ~ /^[0-9]+$/ {
                name=$1; sub(/:$/, "", name); idx=$NF
            }
            name in labels && /^[ \t]+generation id: [0-9]+$/ { print name, labels[name], idx, $NF }
        '
    } > "$stage"
    /bin/chmod 644 "$stage" && /bin/mv -f "$stage" /var/run/tunnelguard-vpn-owners
) || :

if [ ! -s "$token_file" ] || ! /sbin/pfctl -s info 2>/dev/null | /usr/bin/grep -q '^Status: Enabled'; then
    enabled=$(/sbin/pfctl -E 2>&1)
    token=$(printf '%s\n' "$enabled" | /usr/bin/sed -nE 's/.*Token[[:space:]]*:[[:space:]]*([0-9]+).*/\1/p')
    case "$token" in ''|*[!0-9]*) exit 1;; esac
    umask 077
    printf '%s\n' "$token" > "$token_file"
fi
