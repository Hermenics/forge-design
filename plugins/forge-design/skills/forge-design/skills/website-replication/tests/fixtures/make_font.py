"""Generate an original tiny geometric fixture font; not needed at runtime."""
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from io import BytesIO
import base64
fb=FontBuilder(1000,isTTF=True);names=['.notdef','space','A','B'];fb.setupGlyphOrder(names);fb.setupCharacterMap({32:'space',65:'A',66:'B'})
glyphs={}
for name in names:
    p=TTGlyphPen(None)
    if name in ('A','B'):
        if name=='A':pts=[(60,0),(260,700),(380,700),(580,0),(420,0),(320,450),(220,0)]
        else:pts=[(80,0),(80,700),(460,700),(560,590),(560,420),(450,350),(560,250),(560,100),(460,0)]
        p.moveTo(pts[0]);[p.lineTo(x) for x in pts[1:]];p.closePath()
    glyphs[name]=p.glyph()
fb.setupGlyf(glyphs);fb.setupHorizontalMetrics({n:(650,0) for n in names});fb.setupHorizontalHeader(ascent=800,descent=-200);fb.setupNameTable({'familyName':'Forge Fixture Geometry','styleName':'Regular','uniqueFontIdentifier':'ForgeFixtureGeometryRegular','fullName':'Forge Fixture Geometry Regular','psName':'ForgeFixtureGeometry-Regular'});fb.setupOS2(sTypoAscender=800,sTypoDescender=-200,usWinAscent=800,usWinDescent=200);fb.setupPost();fb.setupMaxp();out=BytesIO();fb.save(out);print(base64.b64encode(out.getvalue()).decode())
