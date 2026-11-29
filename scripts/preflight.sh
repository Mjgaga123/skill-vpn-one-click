#!/usr/bin/env bash
# Read-only Linux inventory. External IPv4 lookup requires --check-egress.

have_command() { command -v "$1" >/dev/null 2>&1; }

locate_os_release() {
    if [ -r /etc/os-release ]; then
        printf '%s\n' /etc/os-release
    elif [ -r /usr/lib/os-release ]; then
        printf '%s\n' /usr/lib/os-release
    fi
}

read_os_value() {
    awk -F= -v key="$2" '
        $1 == key {
            sub(/^[^=]*=/, "")
            gsub(/^["\047]|["\047]$/, "")
            print
            exit
        }
    ' "$1"
}

emit() { printf '%s=%s\n' "$1" "$2"; }

valid_ipv4() {
    [[ "$1" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]] || return 1
    local octet
    local -a octets
    IFS=. read -r -a octets <<< "$1"
    for octet in "${octets[@]}"; do
        (( 10#$octet <= 255 )) || return 1
    done
}

main() {
    set -u
    local network_check=false
    case "${1:-}" in
        --help|-h)
            printf '%s\n' 'Usage: bash preflight.sh [--check-egress]' \
                'Run on the target Linux VPS. No install or configuration changes.' \
                'Default: local inventory only. --check-egress: query api.ipify.org for direct IPv4.'
            return 0 ;;
        --check-egress) network_check=true ;;
        '') ;;
        *) printf '%s\n' 'Unknown option. Use --help.' >&2; return 2 ;;
    esac
    if [ "$#" -gt 1 ]; then
        printf '%s\n' 'Too many arguments. Use --help.' >&2
        return 2
    fi
    if [ "$(uname -s)" != Linux ]; then
        printf '%s\n' 'Run this script on the target Linux VPS. Use the platform-specific instructions for Windows.' >&2
        return 2
    fi

    local release_file='' os_id=unknown os_version=unknown tool state observed
    release_file="$(locate_os_release)"
    if [ -n "$release_file" ]; then
        os_id="$(read_os_value "$release_file" ID)"
        os_version="$(read_os_value "$release_file" VERSION_ID)"
    fi
    emit os.id "${os_id:-unknown}"
    emit os.version "${os_version:-unknown}"
    emit architecture "$(uname -m)"
    emit uid "$(id -u)"
    emit assessment inventory-only
    case "$os_id:$os_version" in
        centos:7|centos:7.*) emit os.review centos-7-eol-check-dependencies-not-an-install-failure ;;
        *) emit os.review verify-selected-release-support ;;
    esac

    for tool in sudo bash curl openssl apt-get yum dnf apk pacman zypper \
        systemctl rc-service docker ufw firewall-cmd nft iptables ss ip free; do
        if have_command "$tool"; then state=present; else state=missing; fi
        emit "tool.$tool" "$state"
    done
    if have_command systemctl; then
        state="$(systemctl is-active x-ui 2>/dev/null)" || state="${state:-unknown}"
        emit x-ui.service "${state:-unknown}"
    fi
    if have_command ss; then
        printf '\n%s\n' '[listening sockets]'
        ss -lntu 2>/dev/null || emit sockets.status unverified
    fi
    if have_command ip; then
        printf '\n%s\n' '[interface addresses; not proof of public reachability]'
        ip -o address show scope global 2>/dev/null || emit interfaces.status unverified
    fi
    if have_command free; then
        printf '\n%s\n' '[memory MiB]'
        free -m 2>/dev/null || emit memory.status unverified
    fi

    printf '\n'
    emit public.inbound unverified-requires-external-test
    emit package.sources unverified
    emit public.ipv6 unverified
    if [ "$network_check" = false ]; then
        emit public.ipv4 unverified-no-external-request
    elif ! have_command curl; then
        emit public.ipv4 unverified-curl-missing
    elif observed="$(curl -q -4 --noproxy '*' --fail --silent --show-error \
        --connect-timeout 5 --max-time 15 https://api.ipify.org/)"; then
        if valid_ipv4 "$observed"; then
            emit public.ipv4.observed "$observed"
            emit public.ipv4.scope this-request-only
        else
            emit public.ipv4 unverified-unexpected-response
        fi
    else
        emit public.ipv4 unverified-request-failed
    fi
}

# Also run when the connector streams this standalone script to bash -s.
if [[ "${BASH_SOURCE[0]:-}" == "$0" || -z "${BASH_SOURCE[0]:-}" ]]; then
    main "$@"
fi
