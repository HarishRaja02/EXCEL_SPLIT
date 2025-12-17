from datetime import time


# Shift timings configuration
SHIFT_TIMINGS = {
    'Morning': {
        'name': 'Morning',
        'start_time': time(7, 30),
        'end_time': time(15, 0),
        'grace_period': 15  # minutes
    },
    'Afternoon': {
        'name': 'Afternoon', 
        'start_time': time(15, 30),
        'end_time': time(23, 30),
        'grace_period': 15
    },
    'Night': {
        'name': 'Night',
        'start_time': time(23, 30),
        'end_time': time(7, 30),
        'grace_period': 15,
        'overnight': True
    }
}

# --- Dynamic Deviation Control ---
SHIFT_DEVIATION_CONFIG = {
    # Minor Deviation (for LATE/ON TIME status)
    'MINOR_DEVIATION_TOLERANCE_HOURS': 2, 
    
    # Major Deviation (for SHIFT_MISMATCH status)
    'MAJOR_DEVIATION_THRESHOLD_HOURS': 4 
}