# lon_channel = [
#     "LongitudinalAcceleration",
#     "VLC_InternalTargetAcceleration"
#     ]
# lat_channel = [
#     "FCM_3_StrngWhlAgReq",
#     "EPS_3_StrngWhlAg"
#     ]


adas_lon_channel = [
    "ADAS_TarTqReq",
    "McuMotWheelTor"
    ]
adas_lat_channel = [
    "ADAS_PinionAgReq",
    "SteerWhlAg"
    ]
apa_lon_channel = [
    "APA_TqReq",
    "McuMotWheelTor"
    ]
apa_lat_channel = [
    "ADAS_PinionAgReq",
    "SteerWhlAg"
    ]
adas_brk_channel = [
    "ADAS_TarAxReq",
    "LgtAcce"
    ]
def GetAdasLon():
    return adas_lon_channel
def GetAdasBrk():
    return adas_brk_channel
def GetAdasLat():
    return adas_lat_channel
def GetApaLon():
    return apa_lon_channel
def GetApasLat():
    return apa_lat_channel