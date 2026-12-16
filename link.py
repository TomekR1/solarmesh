Import("env")
env.Replace(LINKFLAGS=[flag for flag in env["LINKFLAGS"] if flag != "-fno-lto"])

# PlatformIO reports ELF section totals, while bootable images also carry
# padding and headers. Check the actual file against the smaller OTA slot.
def check_app(source, target, env):
    import os
    image=target[0].get_abspath()
    size=os.path.getsize(image)
    limit=0x140000
    print("Application image: %d bytes; OTA space remaining: %d" % (size,limit-size))
    if size>limit:
        raise RuntimeError("Application exceeds SQ6RT OTA slot")

env.AddPostAction("$BUILD_DIR/${PROGNAME}.bin", check_app)
