import numpy as np,smooth
for n in [1,2,3,4,5,7,9]:
 a=np.full((100,100),-20.,dtype='float32');a[50-n//2:50-n//2+n,50-n//2:50-n//2+n]=-1.9
 b=smooth.smooth_array(a,76)
 print(n,float(b.max()),float(b[50,50]),flush=True)
