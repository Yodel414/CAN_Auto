import numpy as np
from scipy.interpolate import interp1d
def GetInterpValue(ramp_seq, target):
    if not ramp_seq:
        print("错误：序列为空，无法进行插值")
        return None
    if len(ramp_seq) < 2:
        print(f"提示：序列仅含1个元素{ramp_seq[0]}，插值结果恒为该值")
        return ramp_seq[0]
    x_original = np.arange(len(ramp_seq))
    y_original = np.array(ramp_seq)
    x_interp = np.linspace(start=x_original[0], stop=x_original[-1], num=100)
    interp_func = interp1d(x_original, y_original, kind='linear', fill_value="extrapolate")

    y_interp_100 = interp_func(x_interp)
    reference_y = y_interp_100[target]
    relative_t = (target/100)*(0.01 * (len(ramp_seq) - 1))
    return reference_y, relative_t

def Interp(seq1,seq2,time1,time2):
    if len(seq1)>len(seq2):
        short_seq,short_time = seq2,time2
        long_seq,long_time = seq1,time1
        
    elif len(seq1)<len(seq2):
        long_seq,long_time = seq2,time2
        short_seq,short_time = seq1,time1
    else:
        return seq1
    
    
    x_original = np.array(short_time)
    x_original = x_original - x_original[0]
    y_original = np.array(short_seq)
    # x_interp = np.linspace(start=x_original[0], stop=x_original[-1], num=len(long_seq))
    x_interp = np.array(long_time)
    x_interp = x_interp - x_interp[0]
    interp_func = interp1d(x_original, y_original, kind='linear', fill_value="extrapolate")
    y_interp = interp_func(x_interp)
    # short_interped = [y_interp[item] for item in x_original]
    return y_interp
    
def AlignSignal(target,feedback):
    target_list = [item['value'] for item in target]
    real_list = [item['value'] for item in feedback]
    target_time_list = [item['timestamp'] for item in target]
    real_time_list = [item['timestamp'] for item in feedback]
    if len(target) > len(feedback):
        real_list = Interp(target_list,real_list,target_time_list,real_time_list)
        real_time_list = target_time_list
    else:
        target_list = Interp(target_list,real_list,target_time_list,real_time_list)
        target_time_list = real_time_list
    return target_list,real_list,target_time_list,real_time_list


