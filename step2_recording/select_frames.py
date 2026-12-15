import json
import os
import random
import numpy as np
import cv2

ROOT = '/mnt/tossdata'
OUT = os.path.join(ROOT, 'export')
PER_TOSS = 10
MISS_PER_TOSS = 1
PER_NEG = 20
BATCH = 700
rng = random.Random(42)

with open(os.path.join(ROOT, 'splits.json')) as fh:
    sp = json.load(fh)
tosses = sp['train'] + sp['val'] + sp['test']
negs = sp['neg_train'] + sp['neg_val'] + sp['neg_test']

items = []
for t in tosses:
    with open(os.path.join(ROOT, t, 'boxes.json')) as fh:
        boxes = json.load(fh)
    hit = [i for i, b in enumerate(boxes) if b]
    miss = [i for i, b in enumerate(boxes) if not b]
    pick = []
    if hit:
        idx = np.linspace(0, len(hit) - 1,
                          min(PER_TOSS, len(hit)))
        pick = [hit[int(round(k))] for k in idx]
    if hit and miss:
        lo, hi = hit[0], hit[-1]
        mid = [i for i in miss if lo < i < hi]
        pool = mid if mid else miss
        pick += rng.sample(pool, min(MISS_PER_TOSS, len(pool)))
    for i in sorted(set(pick)):
        items.append((t, i, boxes[i]))
for t in negs:
    n = np.load(os.path.join(ROOT, t, 'ir.npy'),
                mmap_mode='r').shape[0]
    for k in np.linspace(0, n - 1, PER_NEG):
        items.append((t, int(round(k)), None))

print('frames selected:', len(items))
for bi in range(0, len(items), BATCH):
    chunk = items[bi:bi + BATCH]
    name = 'batch_%02d' % (bi // BATCH + 1)
    bdir = os.path.join(OUT, name)
    if not os.path.isdir(bdir):
        os.makedirs(bdir)
    images = []
    anns = []
    cache = {}
    for j, (t, i, b) in enumerate(chunk):
        if t not in cache:
            cache.clear()
            cache[t] = np.load(os.path.join(ROOT, t, 'ir.npy'),
                               mmap_mode='r')
        img = np.asarray(cache[t][i])
        fn = '%s_f%03d.jpg' % (t.replace('/', '_'), i)
        cv2.imwrite(os.path.join(bdir, fn), img,
                    [cv2.IMWRITE_JPEG_QUALITY, 92])
        images.append({'id': j + 1, 'file_name': fn,
                       'width': int(img.shape[1]),
                       'height': int(img.shape[0])})
        if b:
            x, y, w, h = b
            anns.append({'id': len(anns) + 1, 'image_id': j + 1,
                         'category_id': 1,
                         'bbox': [x, y, w, h], 'area': w * h,
                         'iscrowd': 0, 'segmentation': []})
    coco = {'images': images, 'annotations': anns,
            'categories': [{'id': 1, 'name': 'balloon',
                            'supercategory': ''}]}
    with open(os.path.join(OUT, name + '_coco.json'), 'w') as fh:
        json.dump(coco, fh)
    print('%s: %d frames, %d pre-boxes'
          % (name, len(chunk), len(anns)))
