from skilltest.adapters.groq import convert_tools_to_groq


def test_groq_schema():
    tools = convert_tools_to_groq()

    assert len(tools) == 5

    by_name = {
        tool["function"]["name"]: tool["function"]
        for tool in tools
    }

    assert set(by_name) == {
        "list_files",
        "read_file",
        "write_file",
        "edit_file",
        "search_files",
    }

    # Verify required parameters
    assert by_name["read_file"]["parameters"]["required"] == ["path"]

    assert set(
        by_name["write_file"]["parameters"]["required"]
    ) == {"path", "content"}

    assert set(
        by_name["edit_file"]["parameters"]["required"]
    ) == {"path", "old_text", "new_text"}

    # Verify optional parameters
    assert by_name["list_files"]["parameters"]["required"] == []
    assert by_name["search_files"]["parameters"]["required"] == ["query"]

    print("Groq schema conversion tests passed!")

def test_groq_read_only_schema_is_valid():
    from skilltest.tool_registry import get_tool_definitions

    tools = convert_tools_to_groq(
        get_tool_definitions("read_only")
    )

    assert len(tools) == 3

    for tool in tools:
        function = tool["function"]
        parameters = function["parameters"]

        assert tool["type"] == "function"
        assert function["name"] in {
            "list_files",
            "read_file",
            "search_files",
        }
        assert parameters["type"] == "object"
        assert isinstance(parameters["properties"], dict)
        assert isinstance(parameters["required"], list)

    read_file = next(
        tool["function"]
        for tool in tools
        if tool["function"]["name"] == "read_file"
    )

    assert read_file["parameters"]["required"] == ["path"]


if __name__ == "__main__":
    test_groq_schema()
