SWIFTFLAGS ?= -module-cache-path .build/modules

.PHONY: build test benchmark install uninstall
build: .build/no_store

.build/no_store: Sources/main.swift Sources/Exclusions.swift
	mkdir -p .build
	xcrun swiftc -O $(SWIFTFLAGS) -o $@ $^

.build/measure: Benchmarks/measure.c
	mkdir -p .build
	xcrun clang -Wall -O2 -o $@ $^

test: build
	/usr/bin/python3 Tests/integration.py
	/usr/bin/python3 Tests/exclusions.py

benchmark: build .build/measure
	/usr/bin/python3 Benchmarks/run.py

install: build
	./no_store install

uninstall:
	./no_store uninstall
