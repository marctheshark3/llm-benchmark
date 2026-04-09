"""Main module that uses old_name."""


def process():
    old_name = "hello"
    result = transform(old_name)
    return result


def transform(old_name):
    return old_name.upper()


if __name__ == "__main__":
    print(process())
