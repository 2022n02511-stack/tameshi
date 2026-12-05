# Python Code Organization and Documentation Reference

## 1. Understand the codebase first

Before changing code, identify:
- The purpose of each module.
- Public functions and classes.
- Dependencies between modules.
- Expected input and output formats.
- Existing naming conventions.
- Existing documentation standards.

Avoid making assumptions about how unrelated modules interact.

## 2. Organize modules clearly

- Keep related functionality together.
- Give modules descriptive names.
- Avoid circular imports.
- Separate reusable utilities from application-specific logic.
- Keep module responsibilities focused.

## 3. Use clear naming conventions

Prefer descriptive names for:
- Functions and methods.
- Variables and constants.
- Classes and exceptions.
- Modules and packages.

Use `snake_case` for functions and variables, `PascalCase` for classes, and uppercase names for constants.

Avoid unnecessary abbreviations.

## 4. Write useful documentation

Document:
- The purpose of public functions.
- Expected parameters.
- Return values.
- Important exceptions.
- Non-obvious implementation decisions.

Keep documentation accurate and concise.

Do not document behavior that the implementation does not provide.

## 5. Handle errors consistently

- Raise appropriate exception types.
- Include useful error messages.
- Avoid silently ignoring unexpected failures.
- Preserve the original exception when re-raising where appropriate.
- Do not use broad exception handling unless necessary.

## 6. Keep interfaces consistent

Public functions should have predictable inputs and outputs.

When modifying an interface:
- Identify existing callers.
- Check whether the change is backward compatible.
- Update relevant documentation.
- Update affected tests.

Avoid unnecessary changes to public interfaces.

## 7. Write maintainable code

Prefer:
- Small, focused functions.
- Limited nesting.
- Explicit control flow.
- Reusable helpers where appropriate.
- Consistent formatting.
- Minimal global state.

Avoid excessive abstraction and unnecessary dependencies.

## 8. Test code organization

Check:
- Module imports.
- Public function availability.
- Expected return types.
- Exception behavior.
- Compatibility with existing callers.
- Documentation accuracy.

Run the relevant tests after making changes.

## 9. Review before completion

Confirm that:
- Files are in appropriate locations.
- Imports resolve correctly.
- Names follow project conventions.
- Public interfaces remain consistent.
- Documentation matches the implementation.
- Tests pass.

Do not claim success until the checks have actually completed.

## 10. Working with collections

When working with lists, dictionaries, sets, and tuples:
- Choose the collection type that fits the purpose.
- Use dictionary lookups for key-based access.
- Avoid modifying collections while iterating over them unless intentional.
- Prefer clear comprehensions for simple transformations.
- Use ordinary loops when they make complex logic easier to understand.

## 11. Type hints and interfaces

- Add type hints where they improve readability.
- Use standard types when possible.
- Keep parameter and return annotations consistent.
- Avoid introducing complex types without a clear need.
- Ensure type hints reflect actual runtime behavior.

## 12. Dependencies and project configuration

- Prefer the Python standard library when it is sufficient.
- Check existing dependencies before adding new ones.
- Avoid unnecessary package upgrades.
- Keep configuration in appropriate project files.
- Verify that new imports are available in the project environment.