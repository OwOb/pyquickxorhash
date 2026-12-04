from setuptools import Extension, setup

setup(
    ext_modules=[
        Extension(
            "pyquickxorhash.pyquickxorhash_core",
            sources=["src/csrc/module.c", "src/csrc/quickxorhash.c"],
            # Rebuild when the header changes, and ship it in the sdist.
            depends=["src/csrc/quickxorhash.h"],
        )
    ]
)
