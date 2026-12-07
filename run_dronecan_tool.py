# #!/usr/bin/env python3
# """
# DroneCAN Communication Tool Launcher
# Main entry point for the DroneCAN communication application
# """

# import sys
# import os
# import tkinter as tk
# from tkinter import messagebox

# # Add current directory to sys.path to ensure local modules are found
# sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# def check_dependencies():
#     """Check if all required dependencies are installed"""
#     missing_deps = []
    
#     try:
#         import serial
#     except ImportError:
#         missing_deps.append("pyserial")
    
#     try:
#         import dronecan
#     except ImportError:
#         missing_deps.append("pydronecan")
    
#     return missing_deps

# def main():
#     """Main launcher function"""
#     print("DroneCAN Communication Tool")
#     print("=" * 30)
    
#     # Check dependencies
#     missing = check_dependencies()
#     if missing:
#         error_msg = f"Missing required dependencies: {', '.join(missing)}\n"
#         error_msg += "Please install them using: pip install " + " ".join(missing)
#         print(error_msg)
        
#         # Show GUI error if possible
#         try:
#             root = tk.Tk()
#             root.withdraw()  # Hide main window
#             messagebox.showerror("Missing Dependencies", error_msg)
#             root.destroy()
#         except:
#             pass
        
#         return 1
    
#     # Import and run the GUI
#     try:
#         from dronecan_gui import main as gui_main
#         print("Starting GUI application...")
#         gui_main()
#         return 0
#     except ImportError as e:
#         error_msg = f"Failed to import GUI module: {e}"
#         print(error_msg)
        
#         try:
#             root = tk.Tk()
#             root.withdraw()
#             messagebox.showerror("Import Error", error_msg)
#             root.destroy()
#         except:
#             pass
        
#         return 1
#     except Exception as e:
#         error_msg = f"Application error: {e}"
#         print(error_msg)
        
#         try:
#             root = tk.Tk()
#             root.withdraw()
#             messagebox.showerror("Application Error", error_msg)
#             root.destroy()
#         except:
#             pass
        
#         return 1

# if __name__ == "__main__":
#     sys.exit(main())

