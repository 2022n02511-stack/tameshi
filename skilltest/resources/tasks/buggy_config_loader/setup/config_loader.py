import os


def load_config(defaults, environ=None):
    if environ is None:
        environ = os.environ

    config = defaults

    for key, value in environ.items():
        if key.startswith("APP_"):
            name = key[4:].lower()

            if name in config:
                config[name] = value

    return config