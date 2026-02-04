import numpy as np
from case_construction import Case
from tool import GetInterpValue
class MetricItem:
    start = 0
    terminate = 0
    target = []
    response = []
    test_type = -1
    def __init__(self,target,response,target_time,real_time):
        self.target = target
        self.response = response
        self.target_time = target_time
        self.real_time = real_time
        self.TDL_index1 = 0
        self.TDL_index2 = 0
        self.tdl_fol_index1 = 0
        self.tdl_fol_index2 = 0
        self.tdl_fol_y_ref = 0.0
        self.tdl = 0.0
        self.Td_FOL = 0.0
        self.td_fol_relative_t = 0.0
        self.target_max_top = 0.0
        self.target_max_bottom = 0.0
        self.response_max_top = 0.0
        self.response_max_bottom = 0.0
        self.ess_thr_index = -1
        self.ess_thr_settle_index_bottom = -1
        self.ess_thr_settle_index_top = -1
        self.ESS_Thr_top = 0.0
        self.ESS_FOL = 0.0
        self.Over_Shoot_top = 0.0
        self.Over_Shoot_bottom = 0.0
        self.ESS_Thr_bottom = 0.0
        self.ESS_top = 0.0
        self.ESS_bottom = 0.0
        self.sign = 1
        self.T_wave_type = -1
        self.Over_Shoot_bottom_enable = True
        self.Over_Shoot_top_enable = True
        self.plat_index = 0
        self.indicator_list = [True,True,True,True,True,True]
    def update(self,start,terminate,case_instance):
        case_item = case_instance.case_item
        test_type = int(case_instance.lonlat_type)
        self.start = start
        self.terminate = terminate
        self.test_type = test_type
        self.case_item = case_item
        self.target_arr = np.array(self.target[self.start:self.terminate])
        self.response_arr = np.array(self.response[self.start:self.terminate])
        self.index = case_instance.index
        if case_item == 'BRK':
            self.response_arr = self.response_arr * 9.8
            self.response = [item * 9.8 for item in self.response]
        if test_type == 1:
            self.CalculateTDL()
            self.CalculateTD_FOL()
            if case_item == 'Twave':
                self.CalculateESS_FOL()
                self.CalculateESS_Thr()
                self.CalculateESS()
            self.CalculateOver_Shoot()
        elif test_type == 2:    
            self.CalculateTDL()
            self.CalculateTD_FOL()
            self.CalculateOver_Shoot()
            self.CalculateESS_Thr()
        self.indicator_judge()
    def CalculateTDL(self):
        request_diff = self.target_arr[1:] -self.target_arr[:-1]
        request_time = np.nonzero(request_diff)[0]
        acsend_or_descend = bool((self.target_arr[request_time[1]] - self.target_arr[request_time[0]])>0)
        debounce_frame = 5
        response_time = request_time
        self.acsend_or_descend = acsend_or_descend
        if acsend_or_descend:
            indices = np.where(
                self.response_arr[request_time[0] + 1:] > self.target_arr[request_time[0] + 1])[0][0]
            while not all(
                self.response_arr[i] < self.response_arr[i+1] for i in range(indices,indices + debounce_frame)):
                indices = indices + 1
            response_time = indices
            self.sign = 1
        else:
            indices = np.where(
                self.response_arr[request_time[0] + 1:] < self.target_arr[request_time[0] + 1])[0][0]
            while not all(
                self.response_arr[i] > self.response_arr[i+1] for i in range(indices,indices + debounce_frame)):
                indices = indices + 1
            response_time = indices
            self.sign = -1
        self.tdl = (self.real_time[response_time] - self.target_time[request_time[0]])*1000
        self.TDL_index1 = response_time
        self.TDL_index2 = request_time[0]

    def CalculateTD_FOL(self):  
        if self.test_type == 1 or self.test_type == 2:
            unique_dict = dict.fromkeys(self.target_arr)
            ramp_seq = list(unique_dict.keys())
            rising_index = ramp_seq[0]
            begin_index = np.nonzero(self.target_arr == ramp_seq[1])[0][0] - 1
            begin_time = self.target_time[begin_index]
            plat_index = rising_index
            for index in range(1,len(ramp_seq)):
                if index == len(ramp_seq) - 1:
                    plat_index = index
                    break
                if(self.sign*(ramp_seq[index] - ramp_seq[index-1]) <= 0):
                    plat_index = index
                    break
            # if self.case_item == 'Sine':
            #     plat_index = np.argmax(np.abs(self.target_arr))
            self.plat_index = plat_index
            reference_y, relative_t = GetInterpValue(ramp_seq[0:plat_index],35)
            reference_t = relative_t + begin_time
            self.td_fol_relative_t = relative_t
            response_time = reference_t
            min_diff = 1000
            stop_threshold = 1.5
            if self.case_item == 'BRK':
                response_top_time = self.real_time[np.argmin(self.response_arr)]
            else:
                response_top_time = self.real_time[np.argmax(self.response_arr)]
            end_index = 0
            for i in range(int(len(self.response_arr))):
                if self.real_time[i] < reference_t or self.real_time[i] > response_top_time:
                    continue
                elif response_time != reference_t and (self.real_time[i] - reference_t) > stop_threshold:
                    break
                if abs(self.response_arr[i] - reference_y) < min_diff:
                    min_diff = abs(self.response_arr[i] - reference_y)
                    response_time = self.real_time[i]
                    end_index = i
            
            self.Td_FOL = (response_time - reference_t) * 1000
            self.tdl_fol_index1 = begin_index
            self.tdl_fol_index2 = end_index
            self.tdl_fol_y_ref = reference_y
    def CalculateESS_FOL(self):  
        self.ESS_FOL = 0.0
    def CalculateOver_Shoot(self):  
        if self.test_type == 1 or self.test_type == 2:
            self.Over_Shoot_top = self.response_arr.max() - self.target_arr.max()
            self.target_max_top = self.target_arr.max()
            self.response_max_top = self.response_arr.max()
            self.target_max_bottom = self.target_arr.min()
            if self.case_item == 'Sine':
                self.response_max_bottom = self.response_arr[np.argmax(self.response_arr):].min()
            else:
                self.response_max_bottom = self.response_arr[np.argmax(self.response_arr):].min()
            if self.case_item == 'APAACC' or self.case_item == 'ACC':
                self.Over_Shoot_bottom = 0.0
                self.Over_Shoot_bottom_enable = False
                
            if self.case_item == 'BRK':
                self.Over_Shoot_top = 0.0
                self.Over_Shoot_top_enable = False
                self.response_max_bottom = self.response_arr.min()
            self.Over_Shoot_bottom = self.response_max_bottom - self.target_max_bottom
            
    def CalculateESS_Thr(self): 
        if self.test_type == 1:
            tolerance = 0.1
            exceed_indices_rise = np.where(self.sign*(self.response_arr - self.target_arr.max()) >= 0)[0]
            exceed_indices_fall = np.where(self.sign*(self.response_arr - self.target_arr.min()) >= 0)[0]
            if self.target_arr.max() < 0.05:    #只有向下的斜坡    
                T_wave_type = 1
            elif self.target_arr.min() > -0.05:  #只有向上的斜坡
                T_wave_type = 2
            else:
                T_wave_type = 0                 #有上下两个平台
            self.T_wave_type = T_wave_type
            if T_wave_type == 2 or T_wave_type == 0:
                if exceed_indices_rise.size > 0:
                    self.ess_thr_index_top = int(exceed_indices_rise[0])
                else:
                    self.ess_thr_index_top = -1
                self.ess_thr_settle_index_top = -1
                
                if self.ess_thr_index_top >= 0:
                    start_search = self.ess_thr_index_top
                    window = 10
                    for i in range(start_search, len(self.response_arr) - window + 1):
                        segment = self.response_arr[i:i+window]
                        if np.max(segment) == np.min(segment):
                            self.ess_thr_settle_index_top = i + window - 1
                            break
                        else:
                            normalized = (segment - np.min(segment))/(np.max(segment) - np.min(segment))
                            if(np.var(normalized) < tolerance):
                                self.ess_thr_settle_index_top = i + window - 1
                                break
                    self.ESS_Thr_top =  (self.real_time[self.ess_thr_settle_index_top] - self.real_time[self.ess_thr_index_top])*1000
            elif T_wave_type == 1 or T_wave_type == 0:
                if exceed_indices_fall.size > 0:
                    self.ess_thr_index_bottom = int(exceed_indices_fall[0])
                else:
                    self.ess_thr_index_bottom = -1
                self.ess_thr_settle_index_bottom = -1
                if self.ess_thr_index_bottom >= 0:
                    start_search = self.ess_thr_index_bottom
                    window = 10
                    for i in range(start_search, len(self.response_arr) - window + 1):
                        segment = self.response_arr[i:i+window]
                        if np.max(segment) == np.min(segment):
                            self.ess_thr_settle_index_bottom = i + window - 1
                            break
                        else:
                            normalized = (segment - np.min(segment))/(np.max(segment) - np.min(segment))
                            if(np.var(normalized) < tolerance):
                                self.ess_thr_settle_index_bottom = i + window - 1
                                break
                    self.ESS_Thr_bottom = (self.real_time[self.ess_thr_settle_index_bottom] - self.real_time[self.ess_thr_index_bottom])*1000
        if self.test_type == 2:
            tolerance = 5
            start_search = self.plat_index
            window = 50
            for i in range(start_search, len(self.response_arr) - window + 1):
                segment = self.response_arr[i:i+window]
                if np.max(segment) == np.min(segment):
                    self.ess_thr_settle_index_top = i + window - 1
                    break
                else:
                    normalized = (segment - np.min(segment))/(np.max(segment) - np.min(segment))
                    if(np.var(normalized) < tolerance):
                        self.ess_thr_settle_index_top = i + window - 1
                        break
            if self.case_item == 'BRK':
                self.ESS_Thr = np.min(self.target_arr) - self.response_arr[self.ess_thr_settle_index_top]
                self.acc_max_target = np.min(self.target_arr)
                self.acc_ess_response = self.response_arr[self.ess_thr_settle_index_top]
            else:   
                self.ESS_Thr = np.max(self.target_arr) - self.response_arr[self.ess_thr_settle_index_top]
                self.acc_max_target = np.max(self.target_arr)
                self.acc_ess_response = self.response_arr[self.ess_thr_settle_index_top]
    def CalculateESS(self):  
        if self.T_wave_type == 1:
            self.ESS_bottom = self.target_arr[self.ess_thr_index_bottom] - self.response_arr[self.ess_thr_settle_index_bottom]
            self.ESS_Thr_top = 0.0
        elif self.T_wave_type == 2:
            self.ESS_top = self.target_arr[self.ess_thr_index_top] - self.response_arr[self.ess_thr_settle_index_top]
            self.ESS_bottom = 0.0
        else:
            self.ESS_bottom = self.target_arr[self.ess_thr_index_bottom] - self.response_arr[self.ess_thr_settle_index_bottom]
            self.ESS_top = self.target_arr[self.ess_thr_index_top] - self.response_arr[self.ess_thr_settle_index_top]
    
    def indicator_judge(self):
        tdl = 100
        td_fol = 100
        A = max(abs(self.target_arr))
        ess_fol = max(3.2 ,0.2 * A)
        overshoot = max(0.5 ,0.005 * A)
        ess_thr = 200
        ess = overshoot
        if self.case_item == 'ADAS_ACC':
            tdl = 50    
            overshoot =  max(10 ,0.1 * A)
            ess_thr = max(5 ,0.05 * A)
            if self.index <= 92:
                td_fol = 100
            elif self.index <= 98:
                td_fol = 200
            elif self.index <= 104:
                td_fol = 100
            elif self.index <= 110:
                td_fol = 200
            elif self.index <= 116:
                td_fol = 100
            elif self.index <= 122:
                td_fol = 200
        if self.case_item == 'BRK':
            tdl = 200   
            td_fol = 600 
            overshoot =  max(0.2 ,0.1 * A)
            ess_thr = max(0.1 ,0.05 * A)
        if self.case_item == 'APAACC':
            tdl = 60   
            td_fol = 100 
            ess_fol = 150
            if A <= 300:
                overshoot =  50
                ess_thr = 30
            elif A <= 1000:
                overshoot =  80
                ess_thr = 50
            else:
                overshoot =  max(100 ,0.08 * A)
                ess_thr = max(100 ,0.05 * A)
                
        self.indicator_list = [
            self.tdl < tdl,
            self.Td_FOL < td_fol,
            self.ESS_FOL < ess_fol,
            (self.Over_Shoot_bottom < overshoot or self.Over_Shoot_top < overshoot) and 
            (self.Over_Shoot_bottom <= 0 and self.Over_Shoot_top >= 0),
            self.ESS_top < ess and self.ESS_bottom < ess,
            self.ESS_top < ess and self.ESS_bottom < ess]
        