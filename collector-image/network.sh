#!/bin/sh
set -u
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
connect_dhcp() {
    iface=$1
    ip link set "$iface" up 2>/dev/null || return 1
    timeout 20 udhcpc -i "$iface" -s /opt/collector/udhcpc.sh -n -q -t 3 -T 4 >/dev/null 2>&1
}
check_internet() {
    timeout 20 python3 -c 'import urllib.request; urllib.request.urlopen("https://raw.githubusercontent.com/dortania/build-repo/builds/latest.json", timeout=12).close()' 2>/dev/null
}
for path in /sys/class/net/*; do
    iface=${path##*/}
    [ "$iface" = lo ] && continue
    [ -d "$path/wireless" ] && continue
    echo "Trying wired network: $iface"
    connect_dhcp "$iface" && break
done
# RTCs can be unset; attempt NTP when available. HTTPS remains verified.
timeout 15 ntpd -n -q -p time.cloudflare.com >/dev/null 2>&1 || :
while ! check_internet; do
    echo 'Internet unavailable. [r] retry wired, [w] configure Wi-Fi, [s] shell, [q] return'
    read -r choice
    case "$choice" in
      r|R)
        for path in /sys/class/net/*; do
          iface=${path##*/}; [ "$iface" = lo ] && continue
          [ -d "$path/wireless" ] && continue
          connect_dhcp "$iface" && break
        done ;;
      w|W)
        echo 'Wireless interfaces:'
        for path in /sys/class/net/*; do [ -d "$path/wireless" ] && echo "  ${path##*/}"; done
        printf 'Interface: '; read -r iface
        case "$iface" in ''|*[!a-zA-Z0-9_.-]*) echo 'Invalid interface'; continue ;; esac
        [ -d "/sys/class/net/$iface/wireless" ] || { echo 'Wireless interface unavailable'; continue; }
        printf 'SSID: '; read -r ssid
        printf 'WPA/WPA2 passphrase: '; stty -echo; read -r pass; stty echo; echo
        umask 077
        printf '%s\n' "$pass" | wpa_passphrase "$ssid" | sed '/^[[:space:]]*#psk=/d' > /run/collector-wpa.conf
        unset pass
        ip link set "$iface" up
        wpa_supplicant -B -i "$iface" -c /run/collector-wpa.conf >/dev/null 2>&1 || { echo 'Wi-Fi setup failed'; continue; }
        sleep 8
        connect_dhcp "$iface" || echo 'Wi-Fi DHCP failed'
        ;;
      s|S) sh ;;
      q|Q) exit 1 ;;
    esac
    timeout 15 ntpd -n -q -p time.cloudflare.com >/dev/null 2>&1 || :
done
echo 'Internet connection verified.'
