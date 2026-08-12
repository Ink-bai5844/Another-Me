from enum import IntFlag

import comtypes.gen._00020430_0000_0000_C000_000000000046_0_2_0 as __wrapper_module__
from comtypes.gen._00020430_0000_0000_C000_000000000046_0_2_0 import (
    OLE_YPOS_HIMETRIC, OLE_COLOR, Library, VARIANT_BOOL, Default,
    StdFont, FontEvents, OLE_XSIZE_HIMETRIC, CoClass, _lcid, VgaColor,
    HRESULT, _check_version, IEnumVARIANT, IPicture, Picture,
    COMMETHOD, GUID, dispid, OLE_YPOS_CONTAINER, OLE_HANDLE,
    IPictureDisp, StdPicture, FONTNAME, OLE_YSIZE_HIMETRIC, BSTR,
    OLE_XPOS_PIXELS, OLE_XPOS_CONTAINER, typelib_path, IDispatch,
    OLE_ENABLEDEFAULTBOOL, FONTUNDERSCORE, FONTITALIC,
    IFontEventsDisp, Checked, DISPPARAMS, OLE_XSIZE_CONTAINER,
    OLE_XPOS_HIMETRIC, Gray, IFont, Unchecked, FONTSIZE, IUnknown,
    DISPMETHOD, OLE_OPTEXCLUSIVE, OLE_XSIZE_PIXELS, OLE_CANCELBOOL,
    Monochrome, OLE_YSIZE_PIXELS, OLE_YPOS_PIXELS, Font, DISPPROPERTY,
    Color, OLE_YSIZE_CONTAINER, EXCEPINFO, FONTSTRIKETHROUGH,
    FONTBOLD, IFontDisp
)


class OLE_TRISTATE(IntFlag):
    Unchecked = 0
    Checked = 1
    Gray = 2


class LoadPictureConstants(IntFlag):
    Default = 0
    Monochrome = 1
    VgaColor = 2
    Color = 4


__all__ = [
    'IFontEventsDisp', 'Checked', 'OLE_YPOS_HIMETRIC', 'OLE_COLOR',
    'Library', 'OLE_XSIZE_CONTAINER', 'LoadPictureConstants',
    'FONTUNDERSCORE', 'Default', 'OLE_XPOS_HIMETRIC', 'StdFont',
    'FontEvents', 'Gray', 'OLE_XSIZE_HIMETRIC', 'VgaColor', 'IFont',
    'Unchecked', 'FONTSIZE', 'IPicture', 'Picture',
    'OLE_OPTEXCLUSIVE', 'OLE_XSIZE_PIXELS', 'OLE_CANCELBOOL',
    'Monochrome', 'OLE_YSIZE_PIXELS', 'OLE_YPOS_PIXELS', 'Font',
    'OLE_TRISTATE', 'OLE_YPOS_CONTAINER', 'OLE_HANDLE',
    'IPictureDisp', 'Color', 'StdPicture', 'OLE_YSIZE_CONTAINER',
    'FONTNAME', 'FONTSTRIKETHROUGH', 'OLE_YSIZE_HIMETRIC',
    'OLE_XPOS_PIXELS', 'FONTBOLD', 'OLE_XPOS_CONTAINER',
    'typelib_path', 'IFontDisp', 'OLE_ENABLEDEFAULTBOOL', 'FONTITALIC'
]

