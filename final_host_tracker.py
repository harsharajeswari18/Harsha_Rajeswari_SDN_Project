"""
SDN Host Discovery and Dynamic Tracking Service
Description: Detects host join/leave events, maintains a real-time 
database of MAC/IP mappings, and implements basic learning switch logic.
"""
from ryu.base import app_manager
from ryu.controller import ofp_event
from ryu.controller.handler import CONFIG_DISPATCHER, MAIN_DISPATCHER
from ryu.controller.handler import set_ev_cls
from ryu.ofproto import ofproto_v1_3
from ryu.lib.packet import packet, ethernet, arp

class HostDiscoveryFinal(app_manager.RyuApp):
    OFP_VERSIONS = [ofproto_v1_3.OFP_VERSION]

    def __init__(self, *args, **kwargs):
        super(HostDiscoveryFinal, self).__init__(*args, **kwargs)
        # Main database: {mac_address: {ip, port, switch_id, packet_count}}
        self.host_db = {}
        # Mapping for the learning switch logic: {dpid: {mac: port}}
        self.mac_to_port = {}

    @set_ev_cls(ofp_event.EventOFPSwitchFeatures, CONFIG_DISPATCHER)
    def switch_features_handler(self, ev):
        """Install table-miss flow entry to send unknown packets to controller."""
        datapath = ev.msg.datapath
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser

        match = parser.OFPMatch()
        actions = [parser.OFPActionOutput(ofproto.OFPP_CONTROLLER,
                                          ofproto.OFPCML_NO_BUFFER)]
        self.add_flow(datapath, 0, match, actions)

    def add_flow(self, datapath, priority, match, actions, idle=30):
        """Helper to install flow entries with an idle timeout for dynamic updates."""
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        inst = [parser.OFPInstructionActions(ofproto.OFPIT_APPLY_ACTIONS, actions)]
        mod = parser.OFPFlowMod(datapath=datapath, priority=priority,
                                idle_timeout=idle, match=match, 
                                instructions=inst)
        datapath.send_msg(mod)

    @set_ev_cls(ofp_event.EventOFPPacketIn, MAIN_DISPATCHER)
    def _packet_in_handler(self, ev):
        """Handles host discovery via ARP and packet learning."""
        msg = ev.msg
        datapath = msg.datapath
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        in_port = msg.match['in_port']

        pkt = packet.Packet(msg.data)
        eth = pkt.get_protocols(ethernet.ethernet)[0]
        src_mac = eth.src
        dst_mac = eth.dst
        dpid = datapath.id

        # --- 1. HOST DISCOVERY & UPDATE ---
        if src_mac not in self.host_db:
            self.host_db[src_mac] = {
                'ip': '0.0.0.0', # Updated once ARP is captured
                'port': in_port,
                's_id': dpid,
                'pkts': 1
            }
            print(f"\n[!] New Host Joined: {src_mac}")
            self.display_host_details()
        else:
            self.host_db[src_mac]['pkts'] += 1

        # Check for ARP to resolve IP addresses dynamically
        arp_pkt = pkt.get_protocol(arp.arp)
        if arp_pkt:
            if self.host_db[src_mac]['ip'] != arp_pkt.src_ip:
                self.host_db[src_mac]['ip'] = arp_pkt.src_ip
                print(f"[*] IP Resolved for {src_mac}: {arp_pkt.src_ip}")
                self.display_host_details()

        # --- 2. FORWARDING LOGIC (Learning Switch) ---
        self.mac_to_port.setdefault(dpid, {})
        self.mac_to_port[dpid][src_mac] = in_port

        if dst_mac in self.mac_to_port[dpid]:
            out_port = self.mac_to_port[dpid][dst_mac]
        else:
            out_port = ofproto.OFPP_FLOOD

        actions = [parser.OFPActionOutput(out_port)]

        # Install flow entry to the switch to handle subsequent packets
        if out_port != ofproto.OFPP_FLOOD:
            match = parser.OFPMatch(in_port=in_port, eth_dst=dst_mac)
            self.add_flow(datapath, 1, match, actions)

        # Execute PacketOut
        data = None
        if msg.buffer_id == ofproto.OFP_NO_BUFFER:
            data = msg.data
        out = parser.OFPPacketOut(datapath=datapath, buffer_id=msg.buffer_id,
                                  in_port=in_port, actions=actions, data=data)
        datapath.send_msg(out)

    @set_ev_cls(ofp_event.EventOFPPortStatus, MAIN_DISPATCHER)
    def _port_status_handler(self, ev):
        """Detects link failures and removes disconnected hosts from the database."""
        msg = ev.msg
        reason = msg.reason
        port_no = msg.desc.port_no
        dpid = msg.datapath.id
        ofproto = msg.datapath.ofproto

        # Check if the port was deleted or the link went down
        if reason == ofproto.OFPPR_DELETE or msg.desc.state & ofproto.OFPPS_LINK_DOWN:
            print(f"\n[!] Link Down: Switch {dpid}, Port {port_no}")
            
            # Find hosts assigned to this specific switch port
            hosts_to_remove = [mac for mac, info in self.host_db.items() 
                               if info['s_id'] == dpid and info['port'] == port_no]
            
            for mac in hosts_to_remove:
                print(f"[*] Host {mac} disconnected. Removing from database.")
                del self.host_db[mac]
            
            if hosts_to_remove:
                self.display_host_details()

    def display_host_details(self):
        """Console output for real-time monitoring."""
        print("\n" + "="*75)
        print(f"{'MAC Address':<20} | {'IP Address':<15} | {'Location':<12} | {'Pkts'}")
        print("-" * 75)
        for mac, info in self.host_db.items():
            loc = f"s{info['s_id']}-p{info['port']}"
            print(f"{mac:<20} | {info['ip']:<15} | {loc:<12} | {info['pkts']}")
        print("="*75 + "\n")
