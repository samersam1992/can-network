import logging
import os
import time
from datetime import datetime
import json
import threading
class DroneCANLogger:
    def __init__(self, log_dir="logs", log_level=logging.INFO):
        """
        Initialize the DroneCAN logger
        
        Args:
            log_dir (str): Directory to store log files
            log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        """
        self._lock = threading.Lock()
        self.log_dir = log_dir
        self.log_level = log_level
        
        # Create log directory if it doesn't exist
        if not os.path.exists(log_dir):
            os.makedirs(log_dir)
        
        # Setup loggers
        self.setup_loggers()
        
        # Message counters
        self.message_counts = {
            'sent': 0,
            'received': 0,
            'errors': 0
        }
        
        # Session start time
        self.session_start = datetime.now()
        
    def setup_loggers(self):
        """Setup different loggers for different types of events"""
        
        # Main application logger
        self.app_logger = logging.getLogger('dronecan_app')
        self.app_logger.setLevel(self.log_level)
        
        # Communication logger (for CAN messages)
        self.comm_logger = logging.getLogger('dronecan_comm')
        self.comm_logger.setLevel(logging.DEBUG)  # Always capture all comm events
        
        # Error logger
        self.error_logger = logging.getLogger('dronecan_error')
        self.error_logger.setLevel(logging.WARNING)
        
        # Create formatters
        detailed_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        
        simple_formatter = logging.Formatter(
            '%(asctime)s - %(levelname)s - %(message)s'
        )
        
        # Create file handlers
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Main log file
        main_handler = logging.FileHandler(
            os.path.join(self.log_dir, f'dronecan_session_{timestamp}.log')
        )
        main_handler.setFormatter(detailed_formatter)
        
        # Communication log file (detailed CAN messages)
        comm_handler = logging.FileHandler(
            os.path.join(self.log_dir, f'dronecan_comm_{timestamp}.log')
        )
        comm_handler.setFormatter(detailed_formatter)
        
        # Error log file
        error_handler = logging.FileHandler(
            os.path.join(self.log_dir, f'dronecan_errors_{timestamp}.log')
        )
        error_handler.setFormatter(detailed_formatter)
        
        # Console handler for real-time feedback
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(simple_formatter)
        console_handler.setLevel(logging.INFO)
        
        # Add handlers to loggers
        self.app_logger.addHandler(main_handler)
        self.app_logger.addHandler(console_handler)
        
        self.comm_logger.addHandler(comm_handler)
        self.comm_logger.addHandler(main_handler)  # Also log to main file
        
        self.error_logger.addHandler(error_handler)
        self.error_logger.addHandler(main_handler)  # Also log to main file
        self.error_logger.addHandler(console_handler)  # Show errors on console
        
        # Store current log files for reference
        self.current_log_files = {
            'main': os.path.join(self.log_dir, f'dronecan_session_{timestamp}.log'),
            'comm': os.path.join(self.log_dir, f'dronecan_comm_{timestamp}.log'),
            'error': os.path.join(self.log_dir, f'dronecan_errors_{timestamp}.log')
        }
        
    # Add the missing convenience methods
    def log_info(self, message):
        """Log info level messages"""
        self.app_logger.info(message)
        
    def log_error(self, error_message, exception=None):
        """Log errors"""
        self.message_counts['errors'] += 1
        
        if exception:
            self.error_logger.error(f"{error_message}: {str(exception)}", exc_info=True)
        else:
            self.error_logger.error(error_message)
            
    def log_warning(self, warning_message):
        """Log warnings"""
        self.error_logger.warning(warning_message)
        
    def log_debug(self, message):
        """Log debug level messages"""
        self.app_logger.debug(message)
        
    def log_app_event(self, message, level=logging.INFO):
        """Log general application events"""
        self.app_logger.log(level, message)
        
    def log_connection_event(self, port, status, details=None):
        """Log connection events"""
        message = f"Connection to {port}: {status}"
        if details:
            message += f" - {details}"
        self.app_logger.info(message)
        
    def log_sent_message(self, message_type, node_id=None, data=None):
        """Log sent DroneCAN messages"""
        with self._lock:
            self.message_counts['sent'] += 1
            
            log_data = {
                'direction': 'SENT',
                'timestamp': datetime.now().isoformat(),
                'message_type': message_type,
                'node_id': node_id,
                'data': data,
                'message_count': self.message_counts['sent']
            }
        
        # Log to communication logger
        self.comm_logger.info(f"SENT: {message_type} to node {node_id} - {data}")
        
        # Also create a structured log entry
        self._log_structured_message(log_data)
        
    def log_received_message(self, message_type, source_node_id, data=None, raw_data=None):
        """Log received DroneCAN messages"""
        self.message_counts['received'] += 1
        
        # Ensure data is JSON-serializable
        safe_data = self._make_json_safe(data) if data is not None else None
        safe_raw_data = self._make_json_safe(raw_data) if raw_data is not None else None
        
        log_data = {
            'direction': 'RECEIVED',
            'timestamp': datetime.now().isoformat(),
            'message_type': message_type,
            'source_node_id': source_node_id,
            'data': safe_data,
            'raw_data': safe_raw_data,
            'message_count': self.message_counts['received']
        }
        
        # Log to communication logger
        self.comm_logger.info(f"RECV: {message_type} from node {source_node_id} - {safe_data}")
        
        # Also create a structured log entry
        self._log_structured_message(log_data)
            
    def _log_structured_message(self, log_data):
        """Log structured message data to a JSON file for easy parsing"""
        json_log_file = os.path.join(self.log_dir, 'dronecan_messages.jsonl')
        
        try:
            # Ensure all data is JSON-serializable
            safe_log_data = self._make_json_safe(log_data)
            
            with open(json_log_file, 'a') as f:
                f.write(json.dumps(safe_log_data) + '\n')
        except Exception as e:
            self.error_logger.error(f"Failed to write structured log: {e}")

    def _make_json_safe(self, obj):
        """Recursively make an object JSON-safe"""
        if obj is None:
            return None
        elif isinstance(obj, (str, int, float, bool)):
            return obj
        elif isinstance(obj, (list, tuple, set)):
            return [self._make_json_safe(item) for item in obj]
        elif isinstance(obj, dict):
            return {key: self._make_json_safe(value) for key, value in obj.items()}
        elif hasattr(obj, '__dict__'):
            # Convert objects to dictionaries
            return {key: self._make_json_safe(value) for key, value in obj.__dict__.items() if not key.startswith('_')}
        else:
            # Convert to string as last resort
            try:
                return str(obj)
            except:
                return repr(obj)
            
    def get_session_stats(self):
        """Get statistics for the current session"""
        session_duration = datetime.now() - self.session_start
        
        stats = {
            'session_start': self.session_start.isoformat(),
            'session_duration': str(session_duration),
            'messages_sent': self.message_counts['sent'],
            'messages_received': self.message_counts['received'],
            'errors': self.message_counts['errors'],
            'log_files': self.current_log_files
        }
        
        return stats
        
    def export_session_summary(self):
        """Export a summary of the current session"""
        stats = self.get_session_stats()
        
        summary_file = os.path.join(
            self.log_dir, 
            f"session_summary_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        )
        
        try:
            with open(summary_file, 'w') as f:
                json.dump(stats, f, indent=2)
            
            self.app_logger.info(f"Session summary exported to {summary_file}")
            return summary_file
            
        except Exception as e:
            self.error_logger.error(f"Failed to export session summary: {e}")
            return None
            
    def close(self):
        """Close all log handlers and export session summary"""
        # Export final session summary
        summary_file = self.export_session_summary()
        
        # Log session end
        self.app_logger.info("DroneCAN session ended")
        self.app_logger.info(f"Final stats: {self.get_session_stats()}")
        
        # Close all handlers
        for logger in [self.app_logger, self.comm_logger, self.error_logger]:
            for handler in logger.handlers[:]:
                handler.close()
                logger.removeHandler(handler)
                
        return summary_file

# Example usage and testing
if __name__ == "__main__":
    # Test the logger
    logger = DroneCANLogger()
    
    # Test the new convenience methods
    logger.log_info("This is an info message")
    logger.log_debug("This is a debug message")
    logger.log_warning("This is a warning message")
    logger.log_error("This is an error message")
    
    # Test different types of logging
    logger.log_app_event("Application started")
    logger.log_connection_event("/dev/ttyUSB0", "Connected", "Baudrate: 2000000")
    
    # Test message logging
    logger.log_sent_message("GetNodeInfo", node_id=127, data={"request_id": 1})
    logger.log_received_message("NodeStatus", source_node_id=125, 
                               data={"health": "OK", "mode": "Operational"})
    
    # Get stats
    # print("Session stats:", logger.get_session_stats())
    
    # Close logger
    summary_file = logger.close()
    # print(f"Session summary saved to: {summary_file}")