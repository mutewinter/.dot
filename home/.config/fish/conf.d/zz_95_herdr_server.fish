# Start the herdr server from the first Ghostty shell on a desktop Mac. Panes
# keep the login session of whatever started the server, and one started by an
# SSH client reconnecting after a reboot can't read the keychain. Ghostty rather
# than a LaunchAgent, whose children hang opening files in iCloud Drive.
# `herdr server` keeps the caller's session.
if status is-interactive; and test "$TERM_PROGRAM" = ghostty; and not set -q SSH_CONNECTION; and set -q SECURITYSESSIONID; and command -q herdr
    if herdr status server --json 2>/dev/null | string match -q '*"running":false*'
        and test (bash ~/.dot/macos/profile.sh) = desktop
        and test (launchctl managername) = Aqua
        nohup herdr server </dev/null &>/dev/null &
        disown
    end
end
