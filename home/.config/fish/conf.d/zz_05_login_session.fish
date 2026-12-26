# A shell whose login session is gone (the window server died and macOS built
# a new session) can no longer reach Mach services: the system resolver,
# notifyd, the keychain. node reports ENOTFOUND and pnpm hangs while dig still
# answers. The herdr server outlives that boundary and strands every pane it
# spawns, so say so the moment such a shell opens. From inside a stranded shell
# the gui domain lookup itself fails ("Reentrancy avoided"), so no asid counts
# as stranded too.
if status is-interactive; and test (uname) = Darwin; and set -q SECURITYSESSIONID
    set -l live (launchctl print gui/(id -u) 2>/dev/null | string match -r 'asid = (\d+)')[2]
    if test -z "$live"; or test (printf '%x' $live) != (string lower $SECURITYSESSIONID)
        set_color yellow
        echo "This shell belongs to a login session that no longer exists; DNS and other system services will hang or fail here."
        echo "Restart the herdr server from a fresh terminal: herdr server stop; and herdr"
        set_color normal
    end
end

# A herdr server started over SSH has no login session at all, so there is no
# SECURITYSESSIONID to compare. Its panes can't read keychain secrets, which gh
# reports as an invalid token.
if status is-interactive; and test (uname) = Darwin; and set -q HERDR_ENV; and not set -q SECURITYSESSIONID
    if not security show-keychain-info ~/Library/Keychains/login.keychain-db &>/dev/null
        set_color yellow
        echo "This herdr server was started outside the desktop login; gh and other keychain logins will fail here (the logins themselves are fine)."
        echo "Restart it from Ghostty on this Mac: herdr server stop; and herdr"
        set_color normal
    end
end
