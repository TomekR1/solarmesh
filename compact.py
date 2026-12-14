Import("env")
env.Replace(AR="riscv32-esp-elf-gcc-ar", RANLIB="riscv32-esp-elf-gcc-ranlib")
env.Append(CCFLAGS=["-flto","-fno-fat-lto-objects"], LINKFLAGS=["-fuse-linker-plugin","-flto=4","-Os","-msave-restore"])
