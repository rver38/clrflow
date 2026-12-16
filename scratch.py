import numpy, os, time
os.system("")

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
         x / ((len(row) - 1) or 1)): numpy.array(c)
        for y, row in enumerate(matrix)
        for x, c in enumerate(row)
        if c is not None
    }
    
    #lCells = len(cells)
    #h, w = 500,500
    new = numpy.zeros((h,w,3),dtype=numpy.float32) # or float16 idk, convert to uint8 later
    
    for y in range(h):
        yn = y / ((h - 1) or 1)
        
        for x in range(w):
            xn = x / ((w - 1) or 1)
            
            total = new[y, x]
            share = 0.0
            
            for k, v in cells.items():
                dy = k[0] - yn
                dx = k[1] - xn
                
                d = (dx ** 2) + (dy ** 2)
                weight = 1 / (d or 1e-9)
                
                total += v * weight
                share += weight
            
            new[y, x] = total / share
    return new.astype(numpy.uint8)

def intempomat(colors, length, endpoint = False, looped = True):
    nColors = len(colors)
    nTrans = nColors - (not looped)
    
    if (nColors - (not endpoint)) > length:
        raise ValueError(f"amount of colors ({nColors}) exceeds output length of {length}: {colors}")
    elif (nColors == 1):
        return numpy.array(colors * (length + looped))
    elif (nColors == length) and endpoint and not looped:
        return numpy.array(colors)

def interpolate(colors, length, endpoint = False, looped = False):
    nColors = len(colors)
    nTrans = nColors - (not looped)
    
    if (nColors - (not endpoint)) > length:
        raise ValueError(f"amount of colors ({nColors}) exceeds output length of {length}: {colors}")
    elif (nColors == 1):
        return numpy.array(colors * (length + looped))
    elif (nColors == length) and endpoint and not looped:
        return numpy.array(colors)
    
    per, remainder = divmod(length, nColors or 1)
    print("inside", per, remainder)
    
    extendEndpoint = endpoint and remainder > 0
    if extendEndpoint:
        remainder -= 1
    
    ndArrays = []
    for i in range(nTrans):
        cEndpoint = endpoint and (i == nTrans-1)
        cExtra = (i < remainder) + (cEndpoint and extendEndpoint)
        ndArrays.append(numpy.linspace(
            colors[i], colors[(i+1)%nColors],
            num = max(1 + cEndpoint, (per + cExtra)),
            endpoint = cEndpoint,
            dtype = int
        ))
    
    return numpy.concatenate(ndArrays)

def upscale(shape: numpy.array, h, w, looped=False):
    rows = numpy.zeros((shape.shape[0], w, 3), dtype=int)
    
    for y, row in enumerate(shape):
        rows[y] = interpolate(row, w, True, looped)
    
    new = numpy.zeros((h,w,3), dtype=int)
    
    for x, col in enumerate(rows.swapaxes(0,1)):
        new[:, x] = interpolate(col, h, True, looped)
    
    return new

anx = time.perf_counter()
x = fill([
    [(255, 75, 75), (255, 174, 66), (255, 238, 85), (107, 255, 95), (77, 216, 255), (91, 77, 255), (198, 77, 255)],
    [(45, 0, 247), (0,0,0), (209, 0, 209), (255, 255, 255)],
    [(255, 255, 112),(255, 31, 225),(51, 255, 255)]
    #[(255,0,0), None, None],
    #[None, (0,255,0), None],
    #[None, None, None]
    #[(0,0,0),None],
    #[None, (255,255,255)]
])
b = upscale(x, 47, 100)
print(time.perf_counter() - anx)

#print(interpolate([(255, 255, 112),(255, 31, 225),(51, 255, 255)], 10, False, False))
#print(interpolate([(255, 255, 112),(255, 31, 225),(51, 255, 255)], 10, False, True))

#exit()
#15
for row in b:
    for c in row:
        r,g,b = c
        print(f"\033[38;2;{r};{g};{b}m#",end="",flush=False)
    print()
    #time.sleep(0.001)