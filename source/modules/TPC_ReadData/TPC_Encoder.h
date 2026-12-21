#ifndef TPC_Encoder_h
#define TPC_Encoder_h 1

#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <iomanip>
#include <fstream>
#include <sstream>
#include <string>
#include <filesystem>
#include <vector>
#include <anlnext/BasicModule.hh>

using namespace anlnext;

class TPC_Encoder {
 public:
  TPC_Encoder(std::string, bool, int, bool, bool);
  ~TPC_Encoder();

  int         Init();
  int         GetEventID(unsigned&);

  unsigned    TrackSize()                  {return track.size();};
  int         TrackData(int ntr)           {return track[ntr];};
  short       FADC_data(int a, int b)      {return fadc[a][b];};
  unsigned    GetNtime()                   {return m_N_time;};
  // true when a file of this board could not be read (it exists but open failed,
  // or a read failed in the middle); the run must not be treated as complete then
  bool        IOError() const              {return io_error_;};
  // the largest file number found when the run directory was scanned; a file up to this
  // number that cannot be opened is an error, also when it has gone since (not the end)
  void        SetLastFile(int n)           {last_file_ = n;};
  
  
 private:
  std::string      FileName(bool);
  unsigned         ReadData(int&);
  unsigned         ReadData(int&, unsigned);
  int              ReadByte(char&);
  void             Unread(unsigned);
  int              OpenNext();
  
  std::string      dir;
  bool             ac_flag, rev_flag, ntime_flag;
  int              id, N_file;
  std::ifstream    raw;
  short            fadc[4][512];
  unsigned         m_N_time = 0;
  bool             io_error_ = false;
  bool             ended_ = false;     // the file sequence ended normally (sticky)
  int              last_file_ = 0;
  std::string      unread_;            // bytes pushed back by Unread, last byte first
  std::vector<int> track;
};

#endif
