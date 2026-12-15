# Changelog

## [2.0.0](https://github.com/embedded-pro/e-inverted-pendulum-hardware/compare/v1.0.0...v2.0.0) (2026-12-15)


### ⚠ BREAKING CHANGES

* **board:** the board fails DRC until the conflicting vias are moved.

### Features

* **board:** Cut the order cost with 0.45 / 0.30 mm vias ([#18](https://github.com/embedded-pro/e-inverted-pendulum-hardware/issues/18)) ([c284335](https://github.com/embedded-pro/e-inverted-pendulum-hardware/commit/c2843351c1d5a5aad79a26675aa2dc2c8129de66))

## [1.0.0](https://github.com/embedded-pro/e-inverted-pendulum-hardware/compare/v0.1.0...v1.0.0) (2026-12-14)


### ⚠ BREAKING CHANGES

* **board:** the class names change, and scripts that import drv_block need reference/boost-drv8711/boost_drv8711.json.

### Features

* **board:** choose ENIG (D-133); fix the release gate's packages ([#15](https://github.com/embedded-pro/e-inverted-pendulum-hardware/issues/15)) ([9ee3092](https://github.com/embedded-pro/e-inverted-pendulum-hardware/commit/9ee3092bbe41c72fb083bfb820c25edb67394fbd))

## 0.1.0 (2026-12-14)


### ⚠ BREAKING CHANGES

* **board:** the class names change, and scripts that import drv_block need reference/boost-drv8711/boost_drv8711.json.
* **board:** the class names change, and scripts that import drv_block need reference/boost-drv8711/boost_drv8711.json.
* **release:** the class names change, and scripts that import drv_block need reference/boost-drv8711/boost_drv8711.json.
* **board:** the class names change, and scripts that import drv_block need reference/boost-drv8711/boost_drv8711.json.

### Features

* **evals:** placement eval case for the hardware-design plugin ([009b835](https://github.com/embedded-pro/e-inverted-pendulum-hardware/commit/009b835fd4ad2aad0b8692ddd2054d926456c662))
* **evals:** placement eval case for the hardware-design plugin ([0f66a2b](https://github.com/embedded-pro/e-inverted-pendulum-hardware/commit/0f66a2bc5068988b0469488986ceee745f6d8aa6))
* phase 0 requirements, pin map, sizing and BOM ([a84e61f](https://github.com/embedded-pro/e-inverted-pendulum-hardware/commit/a84e61f25e2682a0c4a20c0ab0ee35421ed47e0a))
* phase 1 verification, BOM export, CI, gate checklist ([c869860](https://github.com/embedded-pro/e-inverted-pendulum-hardware/commit/c869860306cf1071468adf7b250faa85c8b69dc0))
* **schematic:** generated KiCad 10 schematic, custom library, design calcs ([b84c890](https://github.com/embedded-pro/e-inverted-pendulum-hardware/commit/b84c890a63d0eaaac0ae54ccb92319de72ef382f))
* **simulation:** phase 2 ngspice suite S1-S5; fix hot-plug turn-on and phase-node undershoot ([a36a713](https://github.com/embedded-pro/e-inverted-pendulum-hardware/commit/a36a713c3cb0d2d97bb079c36d7698babc20f719))


### Bug Fixes

* **board:** delete the cradle and bumper holes outside the outline ([#13](https://github.com/embedded-pro/e-inverted-pendulum-hardware/issues/13)) ([ef3321d](https://github.com/embedded-pro/e-inverted-pendulum-hardware/commit/ef3321d0e723ecbeb6d07ff27fe68425adb87c45))
* **board:** resize BAT_F vias, add GND vias and widen thin silk ([#14](https://github.com/embedded-pro/e-inverted-pendulum-hardware/issues/14)) ([9b13354](https://github.com/embedded-pro/e-inverted-pendulum-hardware/commit/9b133541f3c93f64220337e9471fab4ddc1e0781))


### Documentation

* add chassis PCB plan for schematic, simulation and layout ([64bc712](https://github.com/embedded-pro/e-inverted-pendulum-hardware/commit/64bc71289e8b2734d9062213305c562c063e0b15))


### Miscellaneous Chores

* close phase 0 gate, move toolchain to KiCad 10, add datasheet fetcher ([237fc08](https://github.com/embedded-pro/e-inverted-pendulum-hardware/commit/237fc0884c72fbc77d48b72210454fe60ea5ce88))


### Code Refactoring

* **board:** one board, rev A, on hardware-agent-kit ([#10](https://github.com/embedded-pro/e-inverted-pendulum-hardware/issues/10)) ([eb5ad87](https://github.com/embedded-pro/e-inverted-pendulum-hardware/commit/eb5ad87af864b12c494cf5e1cc06dbd76063189a))


### Continuous Integration

* **release:** gate DRC by type and name the bundle by REV (D-128) ([#12](https://github.com/embedded-pro/e-inverted-pendulum-hardware/issues/12)) ([716e42b](https://github.com/embedded-pro/e-inverted-pendulum-hardware/commit/716e42b2f86e9e35e61d4cfdd21b493b681e1982))

## Changelog
