from askql_engine.prompt_engine import build_prompt


def test_build_prompt_without_error():
    prompt = build_prompt('Table: "buses" (10 rows)', "prev q", "Count buses")
    assert prompt == (
        "### DATABASE SCHEMA\n"
        'Table: "buses" (10 rows)\n\n'
        "### CHAT HISTORY (For context)\n"
        "prev q\n\n"
        "### USER QUERY\n"
        "Count buses\n"
    )


def test_build_prompt_with_error_and_previous_sql():
    prompt = build_prompt(
        'Table: "buses" (10 rows)',
        "",
        "Count buses",
        error_message="no such column: bad_col",
        previous_sql="SELECT bad_col FROM buses",
    )
    assert prompt == (
        "### DATABASE SCHEMA\n"
        'Table: "buses" (10 rows)\n\n'
        "### CHAT HISTORY (For context)\n"
        "\n\n"
        "### USER QUERY\n"
        "Count buses\n\n"
        "### PREVIOUS SQL\n"
        "SELECT bad_col FROM buses\n\n"
        "### EXECUTION ERROR\n"
        "The previous SQL you generated failed with this error:\n"
        "no such column: bad_col\n"
        "Please analyze the schema again and fix the SQL query to resolve this error.\n"
    )
