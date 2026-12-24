function claude --description 'Claude Code, starting at medium effort'
    # /effort saves its level as the default for every later session. The flag
    # outranks that saved level, and /effort still works inside the session.
    # An --effort in $argv comes later and wins. A single word first is a
    # subcommand such as `update`, which gets no flag.
    if string match -qr '^[a-z][a-z-]*$' -- "$argv[1]"
        command claude $argv
    else
        command claude --effort medium $argv
    end
end
