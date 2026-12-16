# please dont overthink it

# dependencies
from scipy.interpolate import griddata
from Universal import stripAnsi
import shutil, numpy # importing numpy is slow
# types
from collections.abc import Callable
from typing import Literal
print("imports done")

class RichText:
    def __init__(self, string: str):
        self.string = string
        self.probes = {}
        self.features = {}
        self.metadata = {}
        self.hashes = {}
    
    @staticmethod
    def _toposort(original: dict):
        remaining = {k: tuple(filter(lambda x: x in original, v._featurePredecessors)) for k, v in original.items()}
        layers = {}
        layer = 0

        while remaining:
            if layer >= len(original):
                raise ValueError(f"circular dependency detected:\n{remaining}")
            
            seen = {}
            for k, v in remaining.items():
                layers[k] = layer
                for d in v:
                    seen[d] = remaining[d]
            
            remaining = seen
            layer += 1
        
        return dict(sorted(original.items(), key=lambda x:layers[x[0]], reverse=True))
    
    def addEngine(self, engine: Engine): # this looks ugly
        if not isinstance(engine, Engine):
            raise ValueError("engine must be subclass of the base Engine class")
        
        if (getattr(engine, "probe", None) is not None):
            self.probes[engine.name] = engine
            
        if (not engine.name in self.features) and (getattr(engine, "feature", None) is not None):
            self.features[engine.name] = engine
            self.features = self._toposort(self.features)
        
        self.metadata.update(engine.configuration)
        self.hashes[engine.name] = hash(engine)
        
    def removeEngine(self, engine):
        if isinstance(engine, Engine):
            engine = engine.name
        
        self.probes.pop(engine,None)
        self.features.pop(engine,None)
    
    def __str__(self):
        string = self.string # copy
        
        if (self.hashes.get("string", None) != hash(string)) or (self.metadata.get("stripped_string", None) is None):
            self.metadata["stripped_string"] = stripAnsi(string)
            self.hashes["string"] = hash(string)
            
        ctx = {}
        stripped = self.metadata["stripped_string"]
        
        for engine in self.probes:
            engine.probe(self, ctx, stripped) # gather info and add to ctx. engines can share their own info and measurements
        
        for engine in self.features:
            string = engine.feature(self, ctx, string) # features can also append context here if necessary
            
        return string

class Engine:
    """Engine class. serves as the base for any engine capable of applying features to RichText, given the measurements made by any necessary probes"""
    name = "rver38_Base"
    # prefix engine names with your own username
    _featurePredecessors = ()
    # names of features that must come before the own if installed. you must enforce the presence of predecessor engines/probes yourself in the probe/feature functions.
    
    def __init__(self, *settings):
        # store input settings if necessary
        pass
    
    #def __hash__(self):
        # return a hash of anything hashable
    #    pass
    
    @classmethod
    def addFeaturePredecessor(cls, *names): # for other modules
        cls._featurePredecessors += names
    
    def probe(self, container, ctx): # optional if no data is required for feature
        # measure stuff here and mutate ctx
        pass
    
    def feature(self, container, ctx, string):
        # apply features to string here using ctx and container.metadata, optionally mutate ctx
        return string
    
    def __call__(self, text, *settings):
        if not isinstance(text, RichText):
            text = RichText(text)
        text.addEngine(self)
        return text

def truth(x):
    return x is not None

class ColorMatrix:
    @staticmethod
    def interpolate(colors, length, endpoint = False, looped = False):
        nColors = len(colors)
        transitions = nColors - (not looped)
        # so complex for what
        if (nColors - (not endpoint)) > length:
            raise ValueError(f"amount of colors ({nColors}) exceeds output length of {length}: {colors}")
        elif (nColors == 1):
            return numpy.array(colors * (length + looped))
        elif (nColors == length) and endpoint and not looped:
            return colors
        
        per, remainder = divmod(length, transitions or 1)
        
        extendEndpoint = endpoint and remainder > 0
        if extendEndpoint:
            remainder -= 1
        
        ndArrays = []
        for i in range(transitions):
            endpointCondition = endpoint and (i == transitions - 1)
            extraCondition = (i < remainder) + (endpointCondition and extendEndpoint)
            ndArrays.append(numpy.linspace(
                colors[i], colors[(i+1)%nColors],
                num = max(1 + endpointCondition, (per + extraCondition)),
                endpoint = endpointCondition,
                dtype = int
            ))
        
        return numpy.concatenate(ndArrays)
    
    @staticmethod
    def average(colors):
        colors = numpy.array(colors)
        return colors.sum(axis=0) // len(colors)
    
    @staticmethod
    def getCenterColor(shape): # derive from center if sufficient, corners otherwise, raise if neither
        hMid, hOdd = divmod(len(shape), 2)
        
        rowB = shape[hMid]
        bMid, bOdd = divmod(len(rowB), 2)
        bCenter = rowB[bMid - 1 + bOdd: bMid + 1]
        
        center = None
        useCorners = False
        
        if not hOdd:
            rowA = shape[hMid - 1]
            aMid, aOdd = divmod(len(rowA), 2)
            aCenter = rowA[aMid - 1 + aOdd: aMid + 1]
            
            if (aOdd or bOdd):
                if any(x is None for x in (*aCenter, *bCenter)):
                    useCorners = True
                else:
                    center = ColorMatrix.average((*aCenter, *bCenter))
            else:
                aStart, aEnd = aCenter
                bStart, bEnd = bCenter
                
                diagonal0 = (aStart is not None) and (bEnd is not None)
                diagonal1 = (bStart is not None) and (aEnd is not None)
                
                if not (diagonal0 or diagonal1):
                    useCorners = True
                else:
                    center = ColorMatrix.average(tuple(filter(lambda x: x is not None, (*aCenter, *bCenter))))
        else:
            if any(x is None for x in bCenter):
                useCorners = True
            else:
                center = ColorMatrix.average(bCenter)
        
        if (center is not None) and not useCorners:
            return center
        
        aStart, aEnd = shape[0][0], shape[0][-1]
        zStart, zEnd = shape[-1][0], shape[-1][-1]
        
        diagonal0 = (aStart is not None) and (zEnd is not None)
        diagonal1 = (zStart is not None) and (aEnd is not None)
        
        if not (diagonal0 or diagonal1):
            raise ValueError(
                "if not the 2x2 center, then atleast the shape corners, must consist of atleast two defined cells, forming atleast one diagonally opposite pair; got\n"
                "(\n"
                f"  ({aStart}, ..., {aEnd}),\n"
                 "  :\n"
                f"  ({zStart}, ..., {zEnd})\n"
                ")"
            )
        
        return ColorMatrix.average(tuple(filter(lambda x: x is not None, (aStart, aEnd, zStart, zEnd))))
        
    @staticmethod
    def fulfillRow(row, w): # love dis
        if len(row) == 1:
            return row
        
        new = []
        waiting = []
        for c in row:
            if (c is None) and not waiting:
                new.append(c)
            else:
                waiting.append(c)
            
            if c is not None:
                samples = len(waiting)
                if samples <= 1:
                    continue
                new.extend(ColorMatrix.interpolate((waiting[0], waiting[-1]), samples-1, endpoint=False, looped=False))
                waiting = [c]
        new.extend(waiting)
        
        return ColorMatrix.interpolate(row, w, endpoint=True, looped=False)
    
    @staticmethod
    def getAtT(row, t): # get cell in row closest to index len(row)*t
        i = int(round(len(row) * t))
        return row[i]
    
    def fulfillCornerRows(shape):
        w, h = len(max(shape, key=len)), len(shape)
        columnize = (w == 1)
        
        if (max(w, h) < 2) or (min(w,h) < 1):
            raise ValueError(f"one dimension must be atleast 2, the other atleast 1; got ({w}, {h})")
        
        if columnize: # height is guaranteed to be atleast 2
            shape = zip(*shape)
            w, h = h, w
        shape = list(map(list, shape))
        
        aStart, aEnd = shape[0][0], shape[0][-1]
        
        if h > 1:
            zStart, zEnd = shape[-1][0], shape[-1][-1]
            
            diagonal0 = (aStart is not None) and (zEnd is not None)
            diagonal1 = (zStart is not None) and (aEnd is not None)
            
            if not (diagonal0 or diagonal1): # adjacent or insufficient
                raise ValueError(
                    "a 2D shape must have atleast two defined corners, forming atleast one diagonally opposite pair; got\n"
                    "(\n"
                    f"  ({aStart}, ..., {aEnd}),\n"
                     "  :\n"
                    f"  ({zStart}, ..., {zEnd})\n"
                    ")"
                )
            
            if not (diagonal0 and diagonal1): # atleast one corner not defined
                center = ColorMatrix.getCenterColor(shape)
                if aStart is None:
                    shape[0][0] = center
                if aEnd is None:
                    shape[0][-1] = center
                if zStart is None:
                    shape[-1][0] = center
                if zEnd is None:
                    shape[-1][-1] = center
            
            shape[-1] = ColorMatrix.fulfillRow(shape[-1], w)
        elif None in (aStart, aEnd):
            raise ValueError(f"an ending of the 1D shape is ambiguous: {aStart} ... {aEnd}; you must define or remove it")
            
        shape[0] = ColorMatrix.fulfillRow(shape[0], w)
        
        if columnize:
            return list(zip(*shape))
        
        return shape
    
    @staticmethod
    def fulfillShape(shape):
        w, h = len(max(shape, key=len)), len(shape)
        
        if min(w, h) == 1: # since normalizeShape only accepts shapes with defined corners, and 1D shapes are automatically fulfilled, as they are a singular edge.
            return numpy.array(shape)
        
        columnA = []
        columnZ = []
        
        for row in shape:
            columnA.append(row[0])
            columnZ.append(row[-1])
        
        columnA = ColorMatrix.fulfillRow(columnA, h)
        columnZ = ColorMatrix.fulfillRow(columnZ, h)
        
        for y, row in enumerate(shape):
            row[0] = columnA[y]
            row[-1] = columnZ[y]
        
            coordinates = []
            colors = []
        
            for rowIndex, row in enumerate(shape):
                rowLen = len(row)
                y = rowIndex / (h - 1) if h > 1 else 0.0
        
                for cIndex, c in enumerate(row):
                    if c is None:
                        continue
                    elif (len(c) != 3) or max(c) > 255 or min(c) < 0:
                        raise ValueError(f"all defined cells must be valid RGB tuples: three integers in the range 0..255; got {c}")
        
                    x = cIndex / (rowLen - 1) if rowLen > 1 else 0.0
                    coordinates.append((x,y))
                    colors.append(c)
        
            coordinates = numpy.array(coordinates)
            colors = numpy.array(colors)
        
            grid_y, grid_x = numpy.mgrid[0:1:complex(0, h), 0:1:complex(0, w)] # i have no clue what this does
        
            shape = griddata(
                coordinates,
                colors,
                (grid_x, grid_y),
                method="cubic"
            )
        
            nanMask = numpy.isnan(shape)
            if nanMask.any():
                linear_fill = griddata(coordinates, colors, (grid_x, grid_y), method='linear')
                shape[nanMask] = linear_fill[nanMask]
        
            return numpy.clip(shape, 0, 255).astype(numpy.uint8)

    def fulfillShape(shape):
        ...
    
    def __init__(self, shape):
        ...
    def rotate90(self):
        ...
    def rotate180(self):
        ...
    def mirrorX(self):
        ...
    def mirrorY(self):
        ...
        
class ColorMatrix:
    @staticmethod
    def getDimensionTotal(colors, length, looped):
        nColors = len(colors)
        per, remainder = divmod(length, nColors or 1)
        return (per * (nColors + looped)) + remainder
    
    @staticmethod
    def interpolate(colors, length, endpoint = False, looped = False):
        nColors = len(colors)
        transitions = nColors - (not looped)
        # so complex for what
        if (nColors - (not endpoint)) > length:
            raise ValueError(f"amount of colors ({nColors}) exceeds output length of {length}: {colors}")
        elif (nColors == 1):
            return numpy.array(colors * (length + looped))
        elif (nColors == length) and endpoint and not looped:
            return numpy.array(colors)
        
        per, remainder = divmod(length, nColors or 1)
        
        extendEndpoint = endpoint and remainder > 0
        if extendEndpoint:
            remainder -= 1
        ndArrays = []
        for i in range(transitions):
            endpointCondition = endpoint and (i == transitions - 1)
            extraCondition = (i < remainder) + (endpointCondition and extendEndpoint)
            ndArrays.append(numpy.linspace(
                colors[i], colors[(i+1)%nColors],
                num = max(1 + endpointCondition, (per + extraCondition)),
                endpoint = endpointCondition,
                dtype = int
            ))
        
        return numpy.concatenate(ndArrays)
    
    def deriveGrid(shape, w=None, h=None, p=1):
        ...
"""print(ColorMatrix.fulfillShape(
    [
        ((0,0,0),),
        (None,),
        ((255,255,255),),
        (None,),
        ((125,0,0),),
        ((3,3,3),)
    ]
))"""
exit()
a = ColorMatrix.fulfillCornerRows([
    ((0,0,0),  None),
    (None, (255,125,125), None),
    (None, (125,255,125),(125,125,255),None),
    (None, (255,255,255))
])
print(ColorMatrix.fulfillShape(a))

class Gradient(Engine):
    name = "rver38_Gradient"
    _featureDependencies = ('rver38_Align',)
    _presets = {}
    
    @staticmethod
    def _getStringDimensions(text: RichText): 
        lines = text.metadata["stripped_string"].splitlines()
        return len(max(lines, key=len)), len(lines)
    
    @staticmethod
    def _getTerminalDimensions(_):
        return shutil.get_terminal_size((80, 24))
        
    @staticmethod
    def _makeFixedDimensions(dimensions):
        return lambda _: dimensions
    
    @staticmethod
    def _scaleDimensions(dimensions, scale):
        w, h = dimensions
        
        if not all(filter(lambda x: x > 0, dimensions)):
            raise ValueError(f"dimensions must be at minimum (1,1); got {dimensions}")
        
        if isinstance(scale, float): # scale both dimensions
            return (int(w*scale), int(h*scale))
        
        if w >= h: # scale both dimensions such that the bigger dimension is scale, and the aspect ratio stays the same
            return (scale, int((h/w)*scale))
        return (int((w/h)*scale), scale)
    
    def __init__(self, *,
        foregroundMatrix: ColorMatrix = None,
        backgroundMatrix: ColorMatrix = None,
        dimensions: Literal["string", "viewport"] | Callable[[RichText], tuple[int, int]] | tuple[int, int] = "string",
        scale: int | float = 1.0,
        resolution: int = 2
    ):
        if (foregroundMatrix is None) and (backgroundMatrix is None):
            raise ValueError("Gradient requires atleast one Matrix layer")
        if (foregroundMatrix is not None) and not isinstance(foregroundMatrix, ColorMatrix):
            raise ValueError(f"foregroundMatrix must be ColorMatrix; got {foregroundMatrix} instead")
        if (backgroundMatrix is not None) and not isinstance(backgroundMatrix, ColorMatrix):
            raise ValueError(f"backgroundMatrix must be ColorMatrix; got {backgroundMatrix} instead")
        
        match dimensions:
            case "string":
                dimensions = self._getStringDimensions
            case "viewport":
                dimensions = self._getTerminalDimensions
            case (int() as w, int() as h):
                dimensions = self._makeFixedDimensions(dimensions)
            case _ if callable(dimensions):
                pass
            case _:
                raise ValueError(f"dimensions must be Literal['string', 'viewport'], tuple[int, int], or Callable[[RichText], tuple[int, int]]; got {dimensions}")
        
        self.configuration = {"gradForeMatrix": foregroundMatrix, "gradBackMatrix": backgroundMatrix, "gradDimensions": dimensions, "gradScale": scale, "gradRes": resolution}
    
    #def __hash__(self):
    #    return hash(self.configuration.values())
    
    def __call__(self, text):
        if not isinstance(text, RichText):
            text = RichText(text)
        text.addEngine(self)
        return text
    
    def probe(self, container, ctx):
        dimensions = container.metadata["gradDimensions"]
        scale = container.metadata["gradScale"]
        
        scaledDim = self._scaleDimensions(dimensions(container), scale)
        
        temp = self.configuration.values() + (scaledDim,)
        ctx["gradDimensions"] = scaledDim
        ctx["gradHash"] = hash(temp)
        
    def feature(self, container, ctx, string):
        ...

#g = Gradient(foregroundMatrix=ColorMatrix(), dimensions=None)
#text = g("hey")