import tkinter as tk
from tkinter import ttk, messagebox
import socket
import ipaddress
import threading
import os
from tkinter import PhotoImage
from concurrent.futures import ThreadPoolExecutor, as_completed
import time

found_servers = []  # Store found servers globally
PORT = 6112  # Port is fixed to 6112
scan_running = False  # Track if a scan is running
max_workers = 255  # Number of concurrent threads

# Tooltip helper
class ToolTip:
    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        self.tipwindow = None
        widget.bind("<Enter>", self.show_tip)
        widget.bind("<Leave>", self.hide_tip)
    def show_tip(self, event=None):
        if self.tipwindow or not self.text:
            return
        x, y, cx, cy = self.widget.bbox("insert")
        x = x + self.widget.winfo_rootx() + 25
        y = y + self.widget.winfo_rooty() + 20
        self.tipwindow = tw = tk.Toplevel(self.widget)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{x}+{y}")
        label = tk.Label(tw, text=self.text, justify=tk.LEFT,
                         background="#ffffe0", relief=tk.SOLID, borderwidth=1,
                         font=("Segoe UI", 9))
        label.pack(ipadx=6, ipady=2)
    def hide_tip(self, event=None):
        tw = self.tipwindow
        self.tipwindow = None
        if tw:
            tw.destroy()

def is_port_open(ip, port=PORT, timeout=0.1):  # Reduced timeout from 0.5 to 0.1 seconds
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(timeout)
            s.connect((ip, port))
            return True
    except:
        return False

def check_server():
    ip = ip_entry.get().strip()
    port = PORT
    result_label.config(text="Checking...", foreground="#1976d2")
    root.update()
    
    if is_port_open(ip, port):
        result = f"Server found at {ip}:{port}"
        result_label.config(text=result, foreground="#388e3c")
    else:
        result = f"No server at {ip}:{port}"
        result_label.config(text=result, foreground="#d32f2f")
    log_box.config(state=tk.NORMAL)
    log_box.insert(tk.END, result + "\n")
    log_box.see(tk.END)
    log_box.config(state=tk.DISABLED)

def scan_range():
    global scan_running
    if scan_running:
        return
    start_ip = start_ip_entry.get().strip()
    end_ip = end_ip_entry.get().strip()
    
    global found_servers
    found_servers = []  # Reset before each scan
    try:
        port = PORT
        start = ipaddress.IPv4Address(start_ip)
        end = ipaddress.IPv4Address(end_ip)
        if start > end:
            raise ValueError("Start IP must be less than or equal to End IP.")
    except Exception as e:
        result = f"Invalid input: {e}"
        result_label.config(text=result, foreground="#ffa000")
        log_box.config(state=tk.NORMAL)
        log_box.insert(tk.END, result + "\n")
        log_box.see(tk.END)
        log_box.config(state=tk.DISABLED)
        return
    
    total_ips = int(end) - int(start) + 1
    result_label.config(text=f"Scanning range... ({total_ips} IPs)", foreground="#1976d2")
    log_box.config(state=tk.NORMAL)
    log_box.insert(tk.END, f"\n[~] Scanning {start} to {end} on port {port} ({total_ips} IPs)...\n")
    log_box.see(tk.END)
    log_box.config(state=tk.DISABLED)
    
    scan_running = True
    scan_button.config(state=tk.DISABLED)
    stop_button.config(state=tk.NORMAL)
    threading.Thread(target=scan_range_thread, args=(start, end, port), daemon=True).start()

def stop_scan():
    global scan_running
    scan_running = False
    result_label.config(text="Scan stopped by user.", foreground="#ffa000")
    stop_button.config(state=tk.DISABLED)
    scan_button.config(state=tk.NORMAL)

def scan_range_thread(start, end, port):
    global found_servers, scan_running
    found_servers = []
    start_time = time.time()
    checked_count = 0
    total_ips = int(end) - int(start) + 1
    
    # Create list of IPs to scan
    ips_to_scan = [str(ipaddress.IPv4Address(i)) for i in range(int(start), int(end) + 1)]
    
    # Use ThreadPoolExecutor for concurrent scanning
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        # Submit all tasks
        future_to_ip = {executor.submit(is_port_open, ip, port): ip for ip in ips_to_scan}
        
        # Process completed tasks
        for future in as_completed(future_to_ip):
            if not scan_running:
                break
                
            ip = future_to_ip[future]
            checked_count += 1
            
            try:
                is_open = future.result()
                if is_open:
                    msg = f"[+] Server found: {ip}:{port}\n"
                    found_servers.append(f"{ip}:{port}")
                    
                    # Log found servers immediately
                    log_box.config(state=tk.NORMAL)
                    log_box.insert(tk.END, msg)
                    log_box.see(tk.END)
                    log_box.config(state=tk.DISABLED)
                
                # Update progress every 10 IPs or when server found
                if checked_count % 10 == 0 or is_open:
                    progress = (checked_count / total_ips) * 100
                    elapsed = time.time() - start_time
                    rate = checked_count / elapsed if elapsed > 0 else 0
                    status_msg = f"Progress: {progress:.1f}% ({checked_count}/{total_ips}) - {rate:.1f} IPs/sec"
                    result_label.config(text=status_msg, foreground="#1976d2")
                
            except Exception as e:
                log_box.config(state=tk.NORMAL)
                log_box.insert(tk.END, f"[!] Error checking {ip}: {e}\n")
                log_box.see(tk.END)
                log_box.config(state=tk.DISABLED)
    
    # Final summary
    elapsed_time = time.time() - start_time
    if scan_running:
        summary = f"[✓] Scan complete in {elapsed_time:.1f}s. {len(found_servers)} server(s) found.\n"
        result_label.config(text=summary, foreground="#388e3c" if found_servers else "#d32f2f")
    else:
        summary = f"[!] Scan stopped after {elapsed_time:.1f}s. {len(found_servers)} server(s) found.\n"
        result_label.config(text=summary, foreground="#ffa000")
    
    log_box.config(state=tk.NORMAL)
    log_box.insert(tk.END, summary)
    if found_servers:
        log_box.insert(tk.END, "[~] Found servers:\n" + "\n".join(found_servers) + "\n")
    log_box.see(tk.END)
    log_box.config(state=tk.DISABLED)
    
    scan_running = False
    stop_button.config(state=tk.DISABLED)
    scan_button.config(state=tk.NORMAL)

def show_found_servers():
    if not found_servers:
        messagebox.showinfo("Found Servers", "No servers found yet.")
    else:
        messagebox.showinfo("Found Servers", "\n".join(found_servers))

def clear_log():
    log_box.config(state=tk.NORMAL)
    log_box.delete(1.0, tk.END)
    log_box.config(state=tk.DISABLED)

root = tk.Tk()
root.title("Network Server Scanner")
root.geometry("605x650")
root.configure(bg="#f5f5f5")
root.resizable(False, False)

# Set app icon (.ico for Windows, .png for cross-platform)
try:
    if os.path.exists("myicon.ico"):
        root.iconbitmap("myicon.ico")
    elif os.path.exists("myicon.png"):
        icon = PhotoImage(file="myicon.png")
        root.iconphoto(False, icon)
except Exception as e:
    pass  # Ignore icon errors

# Modern ttk theme
style = ttk.Style()
try:
    style.theme_use('clam')
except:
    pass
style.configure('TFrame', background='#f5f5f5')
style.configure('TLabel', background='#f5f5f5', font=('Segoe UI', 10))
style.configure('Header.TLabel', font=('Segoe UI', 14, 'bold'), background='#f5f5f5', foreground='#A400AA')
style.configure('Section.TLabelframe', font=('Segoe UI', 10, 'bold'), background='#F5F5F5', foreground='#FF0070')
style.configure('Section.TLabelframe.Label', font=('Segoe UI', 10, 'bold'), background='#F5F5F5', foreground='#FF0070')
style.configure('TButton', font=('Segoe UI', 9, 'bold'), padding=4)

main_frame = ttk.Frame(root, padding=8, style='TFrame')
main_frame.pack(fill='both', expand=True)

# Title
# title_label = ttk.Label(main_frame, text="Server Scanner", style='Header.TLabel')
# title_label.grid(row=0, column=0, columnspan=4, pady=(8, 8), sticky='ew')

# Range Scan Section
top_pad = {'padx': 2, 'pady': 2}
range_frame = ttk.Labelframe(main_frame, text="Range Scan", padding=6, style='Section.TLabelframe')
range_frame.grid(row=1, column=0, columnspan=4, sticky='ew', pady=(0, 6))
range_frame.columnconfigure(1, weight=1)
range_frame.columnconfigure(3, weight=1)

start_ip_label = ttk.Label(range_frame, text="Start IP:")
start_ip_label.grid(row=0, column=0, sticky='e', **top_pad)
start_ip_entry = ttk.Entry(range_frame, width=20)
start_ip_entry.grid(row=0, column=1, sticky='w', **top_pad)
start_ip_entry.insert(0, "192.168.106.1")
ToolTip(start_ip_entry, "First IP in the scan range")

end_ip_label = ttk.Label(range_frame, text="End IP:")
end_ip_label.grid(row=0, column=2, sticky='e', **top_pad)
end_ip_entry = ttk.Entry(range_frame, width=20)
end_ip_entry.grid(row=0, column=3, sticky='w', **top_pad)
end_ip_entry.insert(0, "192.168.148.255")
ToolTip(end_ip_entry, "Last IP in the scan range")

range_button = ttk.Button(range_frame, text="Scan Range", command=scan_range)
range_button.grid(row=0, column=6, columnspan=2, sticky='w', pady=(6,0))
ToolTip(range_button, "Scan all IPs in the range for open port 6112")
scan_button = range_button
stop_button = ttk.Button(range_frame, text="Stop Scan", command=stop_scan, state=tk.DISABLED)
stop_button.grid(row=0, column=8, columnspan=2, sticky='w', pady=(6,0))
ToolTip(stop_button, "Stop the current scan")

# Single Check Section
single_frame = ttk.Labelframe(main_frame, text="Single IP Check", padding=6, style='Section.TLabelframe')
single_frame.grid(row=2, column=0, columnspan=4, sticky='ew', pady=(0, 6))
single_frame.columnconfigure(1, weight=1)

ip_label = ttk.Label(single_frame, text="IP Address:")
ip_label.grid(row=0, column=0, sticky='e', **top_pad)
ip_entry = ttk.Entry(single_frame, width=20)
ip_entry.grid(row=0, column=1, sticky='ew', **top_pad)
ip_entry.insert(0, "192.168.141.139")
ToolTip(ip_entry, "IP address to check")

check_button = ttk.Button(single_frame, text="Check Single IP", command=check_server)
check_button.grid(row=0, column=2, sticky='ew', **top_pad)
ToolTip(check_button, "Check if port 6112 is open on the IP")

# Found Servers Button
show_button = ttk.Button(main_frame, text="Show Found Servers", command=show_found_servers)
show_button.grid(row=3, column=0, columnspan=2, pady=(0, 6), sticky='ew')
ToolTip(show_button, "Show all servers found in the last scan")

# Clear Log button
clear_log_button = ttk.Button(main_frame, text="Clear Log", command=clear_log)
clear_log_button.grid(row=3, column=2, columnspan=2, pady=(0, 6), sticky='ew')
ToolTip(clear_log_button, "Clear the log area")

# Result label
result_label = ttk.Label(main_frame, text="", font=('Segoe UI', 9, 'bold'))
result_label.grid(row=4, column=0, columnspan=4, pady=(0, 4), sticky='ew')

# Log box with scrollbar
log_frame = ttk.Labelframe(main_frame, text="Log", padding=4, style='Section.TLabelframe')
log_frame.grid(row=5, column=0, columnspan=4, sticky='nsew', pady=(0,0))
main_frame.rowconfigure(5, weight=1)
log_frame.rowconfigure(0, weight=1)
log_frame.columnconfigure(0, weight=1)
log_scroll = ttk.Scrollbar(log_frame, orient='vertical')
log_box = tk.Text(log_frame, height=7, state=tk.DISABLED, bg="#23272e", fg="#00ff90", font=("Consolas", 9), yscrollcommand=log_scroll.set, borderwidth=0, highlightthickness=0)
log_scroll.config(command=log_box.yview)
log_box.grid(row=0, column=0, sticky='nsew')
log_scroll.grid(row=0, column=1, sticky='ns')

root.mainloop() 