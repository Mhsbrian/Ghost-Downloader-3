# Tests

## Naming

A test file corresponds to one concept and is named after a term in [GLOSSARY.md](../GLOSSARY.md), such as `test_task.py`. Where there is no matching term, it takes the file name of the module under test, such as `test_sysio.py`. Test files for a FeaturePack go in `tests/<pack>/` and the rest in `tests/`; real samples go in `tests/samples/`.

A case name is a short snake_case phrase of "action + result". The file name supplies the subject, so the case name starts from the action, such as `test_delete_finished_keeps_file` in `test_task.py`. The action comes from the verb table in the [root CLAUDE.md](../CLAUDE.md) or from a method of the public interface under test (such as `redownload` or `edit`), the result states the change the user can see, and nouns are GLOSSARY.md terms. Cases are flat in the test file; they go into a test class only when a group of cases must share fixtures or parameters.

## The third platform

Tests are the third platform after desktop and Android: desktop assembles the Engine in `app/startup.py`, Android in `bridge.py`, and tests in `tests/conftest.py`, all in the same way. A platform supplies only three things to the Engine, and fakes are used only in these three places:

- the Engine's constructor arguments;
- the FeaturePacks registered with Feature Service;
- the config file read by `cfg.load`.

In FeaturePack tests, what the platform supplies is `PackServices`, the Binary Runtime and the Pack-level session, and fakes are used only for these objects. Everything else uses real code, and remote servers are played on the local loopback by the `startServer` fixture. Fakes are prefixed with `Fake` and are all defined in `tests/conftest.py`.

## Assertions

A case drives and observes the concept under test only through public interfaces. If some behaviour can be observed only through private members, the interface is wrong, and the implementation should be changed so that the behaviour is visible on the public interface.

Each case corresponds to one user behaviour and asserts what the public interface promises the user: the Task's status, the signals emitted, the files on disk. For example, "the installed program can be executed" is written as `os.access(path, os.X_OK)`. Expected values come from requirements or real samples, not from working through the implementation's algorithm. Every case must answer "what problem does the user hit when this goes red"; do not write a case that cannot answer that, or that only a fake can make go red.

## Scope

Tests cover the Engine and the engine part of FeaturePacks. A View only projects the Engine's state and is verified by screenshots and on real devices; this includes the desktop's `app/view/`, Android's `bridge.py`, FeaturePack cards and `android.py`, and UI text. If logic appears in a View, move it into the Engine and test it there.

## Operating system and event loop

The same set of assertions must hold on Windows, macOS and Linux alike; operating system differences appear only in `app/platform`. Use real objects when real system behaviour is needed, for example starting a real process at a given path with `startProgram`. A case may be skipped only when the environment lacks a capability (such as IPv6), with the missing capability stated in the reason.

Cases that involve connections and transport must run on both the desktop and the Android event loop: in the test file or test class, override `engine` with `@pytest.fixture(params=["desktop", "android"])` and return `startEngine(request.param)`. Transport modules that do not go through the Engine (such as `WebSocketStream`) use `pytest.mark.asyncio(loop_factories=["asyncio", "uvloop"])` instead.
