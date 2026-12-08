from app.main import app

def test_openapi_contract():
    schema = app.openapi()
    assert len(schema["paths"]) == 21
    for path, operations in schema['paths'].items():
        for operation in operations.values():
            success = next(value for code, value in operation['responses'].items() if code.startswith('2'))
            media = 'text/event-stream' if path.endswith('/stream') else 'application/json'
            assert success['content'][media]['schema']

    def validate_refs(value):
        if isinstance(value, dict):
            if '$ref' in value:
                target = schema
                for part in value['$ref'].removeprefix('#/').split('/'):
                    target = target[part]
            for child in value.values():
                validate_refs(child)
        elif isinstance(value, list):
            for child in value:
                validate_refs(child)
    validate_refs(schema)
