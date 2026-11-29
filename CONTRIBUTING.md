# Contributing

Start with [goals](docs/goals.md), [build instructions](docs/build.md), and [current hardware evidence](docs/hardware-tests.md). Small, independently reviewable changes are especially useful.

For a firmware change, identify the exact input version/hash, explain the registration or code path being changed, and provide before/after file hashes. Preserve layout and update behavior unless the proposal separately establishes a safe relocation design. Include full filesystem readback results and distinguish static reasoning from observed player behavior.

For UI work, include a real screen photo when possible, navigation steps, selected control, disc type, and whether USB is connected. Label conceptual mockups clearly. Do not mark an item fixed solely because a resource parses.

Run the firmware-free tests before submitting code. Do not commit firmware images, extracted payload trees, credentials, personal paths, or hardware serial numbers. Generated ISO/BIN/ID files belong in the intended release bundle, with checksums and their applicable ownership/terms documented.

Report optional-service bugs separately from disc playback regressions. Do not generalize one model's result to another model. The project's original-code license remains undecided; discuss the intended contribution license before incorporating third-party source.
