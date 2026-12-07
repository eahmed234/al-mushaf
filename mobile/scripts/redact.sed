# The same edit as harness/redact.js, for files: sed -E -f scripts/redact.sed FILE (simulator.sh uses it).
s#(/Users/|\\/Users\\/)[^/\\" ]+#\1<user>#g
