Output assets/demo.gif
Set Width 110
Set Height 44
Set FontSize 13
Set Padding 18
Set Theme "Dracula"

# 1) baseline a finished Claude Code transcript -> per-class Wilson baseline
Type "decaywatch baseline tests/fixtures/decayed.jsonl"
Sleep 1s
Enter
Sleep 3s

# 2) watch for decay -> live curve + early-stop alert, exit non-zero
Type "decaywatch watch tests/fixtures/decayed.jsonl"
Sleep 1s
Enter
Sleep 5s
