#include "TPC_Encoder.h"

int TPC_Encoder::GetEventID(unsigned& eid){
  int flag = 0;
  unsigned header = 0;
  track.clear();
  do{
    header = ReadData(flag, header);
    if(flag)
      return flag;
  }while(header!=0xeb901964);
  unsigned N_trg = ReadData(flag);
  unsigned N_time = ReadData(flag);
  unsigned N_gso = ReadData(flag);

  unsigned check = ReadData(flag);
  if(check != 0x75504943){
    // not the end marker: it is the first FADC word, read it again. Unread() rather than
    // seekg(-4): the word may straddle two files, and seekg cannot go back into the last one
    // (seekg failed, and the rest of the run was dropped as if it had ended).
    Unread(check);
    for(int i=0; i<512; i++){
      unsigned fadc0 = ReadData(flag);
      unsigned fadc1 = ReadData(flag);

      if(rev_flag){
	fadc[1][i] = (fadc0 >> 16) & 0x3ff;
	fadc[0][i] = fadc0 & 0x3ff;
	fadc[3][i] = (fadc1 >> 16) & 0x3ff;
	fadc[2][i] = fadc1 & 0x3ff;
      }
      else{
	fadc[0][i] = (fadc0 >> 16) & 0x3ff;
	fadc[1][i] = fadc0 & 0x3ff;
	fadc[2][i] = (fadc1 >> 16) & 0x3ff;
	fadc[3][i] = fadc1 & 0x3ff;
      }
    }

    unsigned tmp = ReadData(flag);
    for(int i=0; i<1024; i++){
      unsigned clk = ReadData(flag);
      if(clk == 0x75504943){
	break;
      }

      unsigned trk[4] = {0, 0, 0, 0};
      for(int ch=0; ch<4; ch++){
	unsigned raw_trk = ReadData(flag);

	if(rev_flag){
	  int cr = 2 * (1-((int)(ch/2))) + (ch%2);
	  int tmp_data=0;
	  for(int bit=0; bit<32; bit++){
	    int br = 2*((int)bit/2)+(1-bit%2);
	    tmp_data |= ((raw_trk >> (bit)) & 0x1) << br;
	  }
	  trk[cr] = tmp_data;
	}
	else
	  trk[3-ch] = raw_trk;
   
      }
      
      track.push_back(clk);
      for(int ch=0; ch<4; ch++)
	track.push_back(trk[ch]);
    }
  }
  if(io_error_)  return 3;   // the reads above do not check flag; do not use a half-read event
  if(ended_)     return 2;   // the last file ended inside this event (normal end, as before)
   m_N_time = N_time;
  
  if(ntime_flag)
    //eid = N_time;
    eid = N_trg ;
  else
    eid = N_gso & 0x1fffffff;
  return 0;
}

std::string TPC_Encoder::FileName(bool next_flag=0){
  if(next_flag)
    N_file++;
  char num[10];
  sprintf(num, "%05d", N_file);
  
  std::string filename = dir + "/tpc_enc_";
  if(ac_flag)   filename += "c";
  else          filename += "a";
  char id_str[10];
  sprintf(id_str, "%02d", id);
  filename += std::string(id_str) + "_" + num + ".raw";

  return filename;
}

int TPC_Encoder::Init(){
  const std::string first = FileName();
  raw.open(first);
  if(raw)
    std::cout << first << std::endl;
  else{
    std::cerr << "TPC_Encoder: ERROR: cannot open " << first << std::endl;
    io_error_ = true;
    return 3;
  }

  bool flag=0;
  int check=0;
  unsigned header=0;
  do{
    header = ReadData(check, header);
    if(check)  break;
    
    if(header == 0xeb901964)
      flag = 1;
  }while(!flag);
  if(check){
    std::cerr << "TPC_Encoder: ERROR: no event header (0xeb901964) in " << first
              << " and the files after it" << std::endl;
    return check;
  }
  Unread(header);   // GetEventID reads the header again (see GetEventID for why not seekg)

  return check;
}

// One byte of the board's file sequence, going on to the next file at the end of a file.
// Returns 0, 2 at the normal end of the sequence, 3 on an I/O error (see OpenNext).
int TPC_Encoder::ReadByte(char& c){
  if(!unread_.empty()){
    c = unread_.back();
    unread_.pop_back();
    return 0;
  }
  if(io_error_)  return 3;   // reported once already
  if(ended_)     return 2;   // after the normal end raw is closed: not an I/O error
  // !raw, not raw.eof(): a stream that failed to open (or was left in a failed
  // state) never sets eofbit, and the caller would loop on garbage forever.
  while(!raw.read(&c, 1)){
    int flag = OpenNext();
    if(flag)  return flag;
  }
  return 0;
}

// Push a word back; ReadByte returns its 4 bytes (most significant first) before reading the file.
void TPC_Encoder::Unread(unsigned word){
  for(int i=0; i<4; i++)
    unread_.push_back((char)((word >> (8*i)) & 0xff));
}

unsigned TPC_Encoder::ReadData(int& flag){
  flag = 0;
  char data[4] = {0, 0, 0, 0};
  int i = 0;
  if(unread_.empty() && !io_error_ && !ended_){
    // usual case: the whole word in this file, one read. At the end of a file (or on an
    // error) read() stops early; ReadByte reads the rest and handles the file change.
    raw.read(data, 4);
    i = (int)raw.gcount();
  }
  for(; i<4; i++){
    flag = ReadByte(data[i]);
    if(flag)  break;
  }

  unsigned val
    = ((data[0] & 0xff) << 24) | ((data[1] & 0xff) << 16)
    | ((data[2] & 0xff) <<  8) | (data[3] & 0xff);
  return val;
}

unsigned TPC_Encoder::ReadData(int& flag, unsigned initial){
  char data = 0;
  flag = ReadByte(data);

  unsigned val = (initial & 0xffffff) << 8 | (data & 0xff);
  return val;
}


// Called when a read failed. Returns 0 when the next file is open, 2 at the normal end
// of the file sequence (the next file does not exist), 3 on an I/O error. Before this,
// an unreadable file (e.g. mode 000 on the NAS) looked the same as the end of the run:
// the board stopped, TPC_ReadData quit the event loop and the run ended with exit code 0.
int TPC_Encoder::OpenNext(){
  if(!raw.eof()){
    // failbit/badbit without eofbit: the read itself failed (EIO on a network mount, ...)
    std::cerr << "TPC_Encoder: ERROR: read failed in the middle of " << FileName(0) << std::endl;
    io_error_ = true;
    return 3;
  }
  raw.close();
  raw.clear();
  const std::string next = FileName(1);
  raw.open(next);
  if(raw){
    std::cout << next << std::endl;
    return 0;
  }
  // symlink_status: a link to a missing file is an unreadable file, not the end
  namespace fs = std::filesystem;
  std::error_code ec;
  const fs::file_status st = fs::symlink_status(next, ec);
  if(st.type() == fs::file_type::not_found)  ec.clear();   // libstdc++ sets ec (ENOENT) for a missing file too
  const bool exists = fs::exists(st);
  if(!exists && !ec && N_file > last_file_){ ended_ = true; return 2; }   // normal end of the run
  std::string why;
  if(ec)            why = " (" + ec.message() + ")";
  else if(!exists)  why = " (it was there when the run started)";
  else              why = " (it exists; permission, or a link to a missing file?)";
  std::cerr << "TPC_Encoder: ERROR: cannot open " << next << why << std::endl;
  io_error_ = true;
  return 3;
}

TPC_Encoder::TPC_Encoder(std::string d_name, bool flag, int b_id, bool reverse, bool ntime){
  dir = d_name;
  ac_flag = flag;
  id = b_id;
  N_file = 0;
  rev_flag = reverse;
  ntime_flag = ntime;
}

TPC_Encoder::~TPC_Encoder(){
}
