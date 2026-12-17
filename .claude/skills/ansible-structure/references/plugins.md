---
source: plugins/README.adoc
rules: PLG-01..PLG-09
---

# Plugins and modules: Python conventions

Detail for rules PLG-01 to PLG-09.
Upstream marks this section as work in progress.

## PLG-01: general Python guidelines

Follow the Ansible [module best practices](https://docs.ansible.com/ansible/latest/dev_guide/developing_modules_best_practices.html) and [developer guide](https://docs.ansible.com/ansible/latest/dev_guide/index.html), and PEP 8.
Start each file with a comment that states its purpose, and say what each function is for.

## PLG-02: document every plugin

Modules, filters, lookups, inventory and callback plugins all need documentation of their input parameters, their outputs, and working examples.
Follow the Ansible guides on plugin configuration and documentation standards and on module documentation.

## PLG-03: Sphinx (reST) docstrings

Use reST docstrings for every class and every function, private ones included, as PEP 257 asks.

```python
def render_unit(name: str, enabled: bool = True) -> str:
    """Render a systemd unit stanza.

    :param name: unit name without suffix
    :type name: str
    :param enabled: whether to add an [Install] section, defaults to True
    :type enabled: bool, optional
    :raises ValueError: if name is empty
    :return: the rendered unit text
    :rtype: str
    """
```

## PLG-04: type hints

Type hints document what each variable holds and let static checkers such as mypy find inconsistent use.

## PLG-05: pytest

Ansible engineering uses pytest. Use it, with `pytest.mark.parametrize` for table-driven cases and the `mocker` fixture for patching.
See [unit testing modules](https://docs.ansible.com/ansible/latest/dev_guide/testing_units_modules.html).
Test naming and coverage rules are in `ansible-lifecycle` (TST-05, TST-07).

## PLG-06: one argument-spec style per collection

A hand-written argument spec can be one nested dictionary or several dictionaries composed together.
Either works. Mixing them in one collection does not.

## PLG-07: small entry files

Keep the file that defines the plugin short.
Move validation and data helpers to `plugins/module_utils/` (for modules) or `plugins/plugin_utils/` (for other plugin types) and import them.

## PLG-08: scaffold with plugin builder

Start new plugins from [`ansible.plugin_builder`](https://github.com/ansible-community/ansible.plugin_builder) so the layout and boilerplate are standard.

## PLG-09: clear error and information messages

A message like `Failed!` makes users read the code. Say what failed and include the values involved.

```python
# Fail with specifics
if actual != expected:
    module.fail_json(
        msg="Checksum of the copied file does not match. Transfer failed.",
        checksum=actual,
        expected_checksum=expected,
    )

# Warn without failing
module.warn(f"Permission denied reading key metadata for {key_id}")

# Announce a deprecation
module.deprecate(
    "Option 'feed_key' is deprecated; use 'client_key'.",
    version="3.0.0",
    collection_name="my.collection",
)

# Detail only at high verbosity, in any plugin type
from ansible.utils.display import Display
display = Display()
display.vvvv(f"Looking up {path}")
```
