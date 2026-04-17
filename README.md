This README is designed to help you hit every mark in the **Evaluation Criteria**, specifically focusing on the documentation and proof of execution requirements.

---

# SDN Host Discovery & Dynamic Monitoring Service

## 1. Problem Statement
In traditional networking, identifying exactly where a device is connected and its current IP-to-MAC mapping requires manual inspection or static tables. This project solves that by using **Software Defined Networking (SDN)**. 

The goal is to create a **Host Discovery Service** using the Ryu controller that:
* Automatically detects when a host joins the network.
* Maps Layer 2 (MAC) and Layer 3 (IP) identities dynamically.
* Updates the network state in real-time if a host disconnects or moves, ensuring the controller always has a "Source of Truth" for the network topology.

---

## 2. Features
* **Host Join Detection:** Listens for `PacketIn` events to identify new MAC addresses.
* **Dynamic Database:** Maintains a Python-based repository of host metadata (MAC, IP, Switch Port, and Packet Activity).
* **ARP-Based IP Resolution:** Updates "0.0.0.0" placeholders to actual IPs as soon as ARP traffic is intercepted.
* **Real-Time Display:** Prints a formatted table to the console whenever the network state changes.
* **Link Failure Awareness:** Uses `EventOFPPortStatus` to detect downed links and immediately remove inactive hosts.

---

## 3. Setup & Execution Steps

### Prerequisites
Ensure you are using **Ubuntu** (VirtualBox recommended) with **Ryu**, **Mininet** and **Python: 3.x** installed.

### Step 1: Install Dependencies
```bash
pip3 install ryu eventlet==0.30.2
```

### Step 2: Configure Environment Path (Temporary)
If your terminal doesn't recognize the `ryu-manager` command:

```bash
export PATH=$PATH:$HOME/.local/bin
```

### Step 3: Run the Controller
Navigate to your project folder and run:

```bash
ryu-manager final_host_tracker.py
```

### Step 4: Launch Mininet
In a **new terminal window**, start a topology:

```bash
sudo mn --controller=remote,ip=127.0.0.1 --mac --topo=single,4 --switch=ovsk,protocols=OpenFlow13
```

### Step 5: Test the Logic
* To see hosts join: `mininet> h1 ping h2`
* To see all hosts: `mininet> pingall`
* To see host removal: `mininet> link s1 h1 down`
* To bring the host back: `mininet> link s1 h1 up`

---

## 4. Expected Output
When running `pingall`, your Ryu terminal should display a table similar to this:

```text
===========================================================================
MAC Address          | IP Address      | Location     | Pkts
---------------------------------------------------------------------------
00:00:00:00:00:01    | 10.0.0.1        | s1-p1        | 12
00:00:00:00:00:02    | 10.0.0.2        | s1-p2        | 8
===========================================================================
```

---

## 5.Screenshots

// Output 1: 
![alt text](discovery_table.png)

// Output 2:
![alt text](host_down.png)

// Output 3:
![alt text](host_re-entered.png)

// Output 4(h1 ping h2):
![alt text](flow_table_validation.png)