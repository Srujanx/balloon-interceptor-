import sys
import numpy as np
name = sys.argv[1]
d = '/mnt/tossdata/' + name + '/'
ir = np.load(d + 'ir.npy', mmap_mode='r')
dp = np.load(d + 'depth.npy', mmap_mode='r')
out = name.replace('/', '_') + '_small.npz'
np.savez_compressed(out,
                    ir=np.asarray(ir[::2, ::2, ::2]),
                    dp=np.asarray(dp[::2, ::2, ::2]))
print('wrote', out)
