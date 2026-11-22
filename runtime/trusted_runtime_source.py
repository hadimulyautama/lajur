"""Reserved server-owned trust composition; no fixture or environment fallback."""

def load_trusted_arguments(_values):
    # Production authority, mapping, tenant credentials and evidence still need
    # a reviewed source. Do not instantiate the synthetic fixture here.
    from server_runtime_configuration import parse_server_plan
    try:
        parse_server_plan(_values)
    except ValueError:
        raise RuntimeError('Trusted runtime unavailable') from None
    # A plan is not a credential, immutable source or revocation authority.
    # No runtime components can be assembled before those providers exist.
    raise RuntimeError('Trusted runtime unavailable')


def load_trusted_runtime(values):
    from hosted_composition import prepare_runtime
    # Exact reviewed factory; only server-owned code supplies its arguments.
    # No module path, component, or readiness flag comes from a request or env.
    arguments = load_trusted_arguments(values)
    if not isinstance(arguments, dict) or 'server_values' in arguments:
        raise RuntimeError('Trusted runtime unavailable')
    return prepare_runtime(server_values=values, **arguments)
