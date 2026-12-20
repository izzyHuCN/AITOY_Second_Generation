"""Offline coefficient fitting functions. Supply independent calibration scores. No embedded weights."""
import numpy as np
def x(q):
    m,h,a,g,e=[float(q[k]) for k in ('joint','head','absolute','fit','edit')]
    return np.array([1.,min(m,1.),max(-.75,min(.75,h)),max(-6.,a)+3,max(-5.,g)+2,.75-e])
def fit(z,y):
    w=np.zeros(z.shape[1]);reg=np.array([.001,1,1,1,1,1])
    for i in range(20):
        p=1/(1+np.exp(-z@w))
        w+=np.linalg.solve((z.T*(p*(1-p)))@z+np.diag(reg),z.T@(y-p)-reg*w)
    return w
