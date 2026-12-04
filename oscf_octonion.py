"""Strict Cayley-Dickson octonions. Extracted from OSCF-CV's verified core.

This *is* a non-associative algebra; scores produced with it are experimental
features, NOT measures of causal effect or evidence of actual physical contact.
"""
import numpy as np
EPS = 1e-10

def quat_mul(a, b):
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return np.array([aw*bw-ax*bx-ay*by-az*bz,
                     aw*bx+ax*bw+ay*bz-az*by,
                     aw*by-ax*bz+ay*bw+az*bx,
                     aw*bz+ax*by-ay*bx+az*bw], dtype=np.float64)

def quat_conj(a):
    return np.array([a[0], -a[1], -a[2], -a[3]], dtype=np.float64)

def oct_mul(x, y):
    x = np.asarray(x, dtype=np.float64); y = np.asarray(y, dtype=np.float64)
    if x.shape != (8,) or y.shape != (8,):
        raise ValueError('Octonion operands must be 8-vectors')
    a,b = x[:4],x[4:]; c,d=y[:4],y[4:]
    return np.concatenate((quat_mul(a,c)-quat_mul(quat_conj(d),b),
                           quat_mul(d,a)+quat_mul(b,quat_conj(c))))

def associator(a,b,c):
    return oct_mul(oct_mul(a,b),c)-oct_mul(a,oct_mul(b,c))

def normalized_associator(a,b,c):
    a=np.asarray(a,dtype=np.float64); b=np.asarray(b,dtype=np.float64); c=np.asarray(c,dtype=np.float64)
    return float(np.linalg.norm(associator(a,b,c)) / max(float(np.linalg.norm(a)*np.linalg.norm(b)*np.linalg.norm(c)),EPS))
