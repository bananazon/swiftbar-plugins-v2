import re
from typing import Any, Dict, get_args, get_origin


class TypedDict:
    def __init__(
        self,
        enforce_schema: bool = True,
        enforce_typing: bool = True,
        schema: Dict[str, Any] = {},
        **params,
    ) -> None:
        """
        Initialize with a schema where keys are the expected fields and
        values are the expected types.
        """
        self._enforce_schema = enforce_schema
        self._enforce_typing = enforce_typing
        self._schema = schema
        self._data = {}
        for k, v in params.items():
            self.__setitem__(k, v)

    def __setitem__(self, key: str, value: Any) -> None:
        """
        Validate the key and value type when setting an item.
        If the key is param1...n, we will allow it.
        """
        if re.match(r"^param[\d+]", key):
            self._data[key] = value
            return
        if self._enforce_schema:
            if key not in self._schema:
                raise KeyError(f'Key "{key}" is not allowed.')
        if self._enforce_typing:
            expected_type = self._schema[key]
            if not self._check_exact_type(value, expected_type):
                raise TypeError(
                    f'Value for "{key}" must be of type {str(expected_type)}'
                )
            self._data[key] = value

    def __getitem__(self, key: str) -> Any:
        """
        Retrieve the value for the given key.
        """
        return self._data[key]

    def __repr__(self):
        """
        String representation of the TypedDict.
        """
        return repr(self._data)

    def __contains__(self, key: str) -> bool:
        """
        Check if a key exists in the TypedDict schema.
        """
        return key in self._data

    def _check_exact_type(self, value, expected_type) -> bool:
        """
        Determine if the value sent is the exact type we want.
        """
        origin = get_origin(expected_type) or expected_type  # Get the base type
        expected_args = get_args(expected_type)  # Get expected type arguments

        # Ensure value is an instance of the base type (list, dict, etc.)
        if not isinstance(value, origin):
            return False

        # If there are expected type arguments, validate each element
        if expected_args:
            if isinstance(value, list):
                return all(isinstance(item, expected_args[0]) for item in value)
            elif isinstance(value, dict):
                key_type, val_type = expected_args
                return all(
                    isinstance(k, key_type) and isinstance(v, val_type)
                    for k, v in value.items()
                )

        return True  # If no generic arguments were provided, it's a match

    def items(self):
        """
        Return a view object that displays a list of dictionary's key-value tuple pairs.
        """
        return self._data.items()

    def pop(self, key: str) -> Dict[str, Any]:
        """
        Remove the item with the specified key from the TypedDict.
        If the key is not present in the data, raise a KeyError.
        """
        if key not in self._data:
            raise KeyError(f'Key "{key}" does not exist in the data.')
        return self._data.pop(key)


class Params(TypedDict):
    def __init__(
        self, enforce_schema: bool = True, enforce_typing: bool = True, **params
    ) -> None:
        super().__init__(
            enforce_schema=enforce_schema,
            enforce_typing=enforce_typing,
            schema={
                # Text Formatting
                "color": str,
                "sfcolor": str,
                "font": str,
                "size": int,
                "md": bool,
                "sfsize": int,
                "length": int,
                "trim": bool,
                "ansi": bool,
                "emojize": bool,
                "symbolize": bool,
                # Visuals
                "dropdown": bool,
                "alternate": bool,
                "image": str,
                "templateImage": str,
                "sfimage": str,
                "sfconfig": str,
                "checked": bool,
                "tooltip": str,
                "badge": str,
                "webview": bool,
                "webvieww": int,
                "webviewh": int,
                # Actions
                "refresh": bool,
                "href": str,
                "bash": str,
                "cmd": list,
                "terminal": bool,
                "stdin": str,
                "shortcut": str,
            },
            **params,
        )
