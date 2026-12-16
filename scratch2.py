import numpy, os, time

os.system("")

p = 2

def srgb_to_linear(c):
    c = numpy.asarray(c, dtype=numpy.float32) / 255.0
    return numpy.where(
        c <= 0.04045,
        c / 12.92,
        ((c + 0.055) / 1.055) ** 2.4
    )

def linear_to_srgb(c):
    c = numpy.clip(c, 0.0, 1.0)
    return numpy.where(
        c <= 0.0031308,
        c * 12.92,
        1.055 * (c ** (1 / 2.4)) - 0.055
    ) * 255.0

def fill(matrix, h=None, w=None):
    if h is None:
        h = len(matrix)
    if w is None:
        w = len(max(matrix, key=len))
    
    for y, row in enumerate(matrix):
        if len(row) == 1:
            matrix[y] = [row[0]] * w
    
    cells = {
        (y / ((h - 1) or 1), 
         x / ((len(row) - 1) or 1)): srgb_to_linear(c)
        for y, row in enumerate(matrix)
        for x, c in enumerate(row)
        if c is not None
    }
    
    new = numpy.zeros((h, w, 3), dtype=numpy.float32)
    
    for y in range(h):
        yn = y / ((h - 1) or 1)
        
        for x in range(w):
            xn = x / ((w - 1) or 1)
            
            total = numpy.zeros(3, dtype=numpy.float32)
            share = 0.0
            
            for k, v in cells.items():
                dy = k[0] - yn
                dx = k[1] - xn
                
                d = (dx ** 2) + (dy ** 2)
                weight = 1 / (d or 1e-9)
                
                total += v * weight
                share += weight
            
            new[y, x] = total / share
    
    return numpy.round(linear_to_srgb(new)).astype(numpy.uint8)

def interpolate(colors, length, endpoint=False, looped=False):
    nColors = len(colors)
    transitions = nColors - (not looped)

    if (nColors - (not endpoint)) > length:
        raise ValueError(f"amount of colors ({nColors}) exceeds output length of {length}: {colors}")
    elif nColors == 1:
        return numpy.array(colors * (length + looped))
    elif (nColors == length) and endpoint and not looped:
        return numpy.array(colors)

    per, remainder = divmod(length, transitions or 1)

    extendEndpoint = endpoint and remainder > 0
    if extendEndpoint:
        remainder -= 1

    ndArrays = []

    for i in range(transitions):
        endpointCondition = endpoint and (i == transitions - 1)
        extraCondition = (i < remainder) + (endpointCondition and extendEndpoint)

        ndArrays.append(
            numpy.linspace(
                colors[i],
                colors[(i + 1) % nColors],
                num=max(1 + endpointCondition, (per + extraCondition)),
                endpoint=endpointCondition,
                dtype=int
            )
        )

    return numpy.concatenate(ndArrays)

def upscale(shape: numpy.array, h, w, looped=False):
    rows = numpy.zeros((shape.shape[0], w, 3), dtype=int)
    
    for y, row in enumerate(shape):
        rows[y] = interpolate(row, w, True, looped)

    new = numpy.zeros((h, w, 3), dtype=int)

    for x, col in enumerate(rows.swapaxes(0, 1)):
        new[:, x] = interpolate(col, h, True)

    return new


import numpy as np

def resize_axis(a, length, axis, looped=False):
    # Move the resized axis to the front.
    a = np.moveaxis(a, axis, 0)
    n = a.shape[0]

    if looped:
        pos = np.arange(length, dtype=np.float32) * (n / length)
    else:
        pos = np.linspace(0, n - 1, length, dtype=np.float32)

    lo = np.floor(pos).astype(np.intp)
    t = (pos - lo).reshape(
        (-1,) + (1,) * (a.ndim - 1)
    )

    if looped:
        hi = (lo + 1) % n
    else:
        hi = np.minimum(lo + 1, n - 1)

    # Float32 avoids unnecessarily large intermediates.
    left = a[lo].astype(np.float32)
    right = a[hi].astype(np.float32)

    out = np.floor(left * (1 - t) + right * t)
    out = np.clip(out, 0, 255).astype(np.uint8)

    return np.moveaxis(out, 0, axis)


def upscale_fast(shape, h, w, looped=False):
    rows = resize_axis(shape, w, axis=1, looped=looped)
    return resize_axis(rows, h, axis=0)

results = []

while True:
    x = fill([
        [(255, 75, 75), (255, 174, 66), (255, 238, 85), (107, 255, 95), (77, 216, 255), (91, 77, 255), (198, 77, 255)],
        [(45, 0, 247), (123, 47, 247), (209, 0, 209), (255, 0, 127)],
        [(255, 255, 112),(255, 31, 225),(51, 255, 255)]
        #[(255,0,0), None, None],
        #[None, (0,255,0), None],
        #[None, None, None]
        #[(0,0,0),None],
        #[None, (255,255,255)]
    ])

    anx = time.perf_counter()
    y = upscale(x, 300, 250)

    results.append(time.perf_counter() - anx)
    anb = time.perf_counter()
    avg = sum(results)/len(results)
    print(avg, time.perf_counter() - anb, flush=False)
    

for row in y:
    for c in row:
        r, g, b = c
        print(f"\033[38;2;{r};{g};{b}mSIGMA", end="", flush=False)
    print(flush=False)