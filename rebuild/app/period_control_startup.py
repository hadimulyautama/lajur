"""Unallocated combined contract. Flags never substitute for a reviewed code pin."""
MODULE=None
REGISTRY_SHA=None

def compiled_contract():
    return type(MODULE)is str and MODULE[:4].isdigit()and int(MODULE[:4])>75 and MODULE[4:5]=='_'and type(REGISTRY_SHA)is str and len(REGISTRY_SHA)==64 and all(c in'0123456789abcdef'for c in REGISTRY_SHA)
