SWIFTFLAGS ?= -module-cache-path .build/modules

.PHONY: build test benchmark install uninstall
build: .build/no-store

.build/no-store: Sources/main.swift Sources/Exclusions.swift
	mkdir -p .build
	xcrun swiftc -O $(SWIFTFLAGS) -o $@ $^

.build/measure: Benchmarks/measure.c
	mkdir -p .build
	xcrun clang -Wall -O2 -o $@ $^

test: build
	/usr/bin/python3 Tests/integration.py
	/usr/bin/python3 Tests/retries.py
	/usr/bin/python3 Tests/exclusions.py
	/usr/bin/python3 Tests/denials.py
	/usr/bin/python3 Tests/migration.py
	/usr/bin/python3 Tests/cask_install.py
	/usr/bin/python3 Tests/release.py

benchmark: build .build/measure
	/usr/bin/python3 Benchmarks/run.py

install: build
	./no-store install

uninstall:
	./no-store uninstall
