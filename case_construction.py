import os
import re
import json
class Case:
    name = ""
    case_item = 0
    sheet_index = 0
    row_num = 0
    lonlat_type = -1
    def __init__(self, name,case_item, sheet_index,row_num,lonlat_type,header,index):
        self.name = name
        self.case_item = case_item
        self.sheet_index = sheet_index
        self.row_num = row_num
        self.lonlat_type = lonlat_type
        self.header = header
        self.index = index
ASSETS = "Assets"
driving_eps_case_info_list = os.path.join(ASSETS, "driving_eps_case_info_list.json")
driving_brk_case_info_list = os.path.join(ASSETS, "driving_brk_case_info_list.json")
driving_ipb_case_info_list = os.path.join(ASSETS, "driving_ipb_case_info_list.json")
parking_ipb_case_info_list = os.path.join(ASSETS, "parking_ipb_case_info_list.json")
cases = [
    'APABrk',
    'DrivingBrk',
    'Driving_EPS_Twave',    
    'Driving_EPS_Sine',
    'DrivingACC',
    'AVP_EPS_Twave',
    'AVP_EPS_Sine',
]

global Driving_EPS_row_num
Driving_EPS_row_num = 2

global DrivingACC_num
DrivingACC_num = 2

global APAACC_num
APAACC_num = 2

global DrivingBRK_num
DrivingBRK_num = 2

def _create_case_instance(name, pattern, case_item, sheet_index, lonlat_type, row_num_global_ref, case_info_file, default_case_name):
    """Helper function to create a case instance based on common logic."""
    global Driving_EPS_row_num, DrivingACC_num, APAACC_num, DrivingBRK_num

    # Update the appropriate global counter based on the reference
    if row_num_global_ref == 'Driving_EPS':
        row_number = Driving_EPS_row_num
        Driving_EPS_row_num = Driving_EPS_row_num + 1
    elif row_num_global_ref == 'DrivingACC':
        row_number = DrivingACC_num
        DrivingACC_num = DrivingACC_num + 1
    elif row_num_global_ref == 'APAACC':
        row_number = APAACC_num
        APAACC_num = APAACC_num + 1
    elif row_num_global_ref == 'DrivingBRK':
        row_number = DrivingBRK_num
        DrivingBRK_num = DrivingBRK_num + 1
    else:
        # If no known reference, use 0 as default
        row_number = 0

    # Extract the number from the name
    if '-' in pattern or '_' in pattern:
        match = re.search(rf"{re.escape(pattern)}[-_]?(\d+)", name)
        # For patterns with - or _ in them, use _ as separator in case_name
        case_name = f"{pattern}_{match.group(1)}"
    else:
        match = re.search(rf"{re.escape(pattern)}[--]?(\d+)", name)
        # For patterns without - or _ in them, use - as separator in case_name
        case_name = f"{pattern}-{match.group(1)}"
    index = int(match.group(1))
    if not match:
        return Case(name, '', 0, 0, -1, [],index)

    # Load case info from the JSON file
    with open(case_info_file, "r", encoding="utf-8") as f:
        case_info_list = json.load(f)

    # Create the case instance
    if case_name not in case_info_list:
        case_instance = Case(
            name, case_item, sheet_index, row_number, lonlat_type, case_info_list[default_case_name],index)
        print('Creating new case instance for:', case_name)
    else:
        case_instance = Case(
            name, case_item, sheet_index, row_number, lonlat_type, case_info_list[case_name],index)

    return case_instance


def CaseClassify(name):
    global Driving_EPS_row_num
    global DrivingACC_num
    global APAACC_num
    global DrivingBRK_num
    case_instance = Case(name, '', 0, 0,-1,[],0)
    if 'APABrk' in name:
        pass
    elif 'DrivingBrk' in name:
        case_instance = _create_case_instance(
            name, 'DrivingBrk', 'BRK', 5, 2, 'DrivingBRK',
            driving_brk_case_info_list, 'DrivingBrk-1'
        )
    elif 'Driving_EPS_Twave' in name:
        case_instance = _create_case_instance(
            name, 'Driving_EPS_Twave', 'Twave', 3, 1, 'Driving_EPS',
            driving_eps_case_info_list, 'Driving_EPS_Twave_1'
        )
    elif 'Driving_EPS_Sine' in name:
        case_instance = _create_case_instance(
            name, 'Driving_EPS_Sine', 'Sine', 3, 1, 'Driving_EPS',
            driving_eps_case_info_list, 'Driving_EPS_Sine_1'
        )
    elif 'DrivingACC' in name:
        case_instance = _create_case_instance(
            name, 'DrivingACC', 'ACC', 6, 2, 'DrivingACC',
            driving_ipb_case_info_list, 'DrivingACC-1'
        )
    elif 'AVP_EPS_Twave' in name:
        pass
    elif 'AVP_EPS_Sine' in name:
        pass
    elif 'APAACC' in name:
        case_instance = _create_case_instance(
            name, 'APAACC', 'APAACC', 9, 2, 'APAACC',
            parking_ipb_case_info_list, 'APAACC-1'
        )
    return case_instance
