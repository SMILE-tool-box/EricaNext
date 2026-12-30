#include "TPC_ReadData.h"

ANLStatus TPC_ReadData::mod_define(){
  define_parameter("root_file", &mod_class::root_file_);
  define_parameter("root_first_entry", &mod_class::root_first_entry_);
  define_parameter("root_skip_unreadable", &mod_class::root_skip_unreadable_);
  define_parameter("data_dir", &mod_class::DataDir);
  define_parameter("extra_data_dirs", &mod_class::ExtraDataDirs);
  define_parameter("reverse_TPC", &mod_class::Reverse);
  define_parameter("TPC_Only", &mod_class::TPC_Only);
  define_parameter("event_id", &mod_class::UseNtime);

  return AS_OK;
}

ANLStatus TPC_ReadData::mod_initialize(){
  initialized_ = true;
  if(!root_file_.empty()) return InitializeROOT();
  if(exist_module("SaveFile")){
    SaveFile* saveModule = nullptr;
    get_module_NC("SaveFile", &saveModule);
    saveModule->cd();
    saveModule->GetDirectory()->mkdir("ReadData");
    saveModule->GetDirectory()->cd("ReadData");
  }
  ANLStatus flag = ScanFiles();
  define_evs("IDcheck_Loopback");


  return flag;
}

ANLStatus TPC_ReadData::mod_begin_run(){
  if(root_tree_) return AS_OK;
  int flag=0;

  for(unsigned i=0; i<N_anode.size(); i++){
    flag |= Anode[i]->Init();
    Event_ID.push_back(0);
  }
  for(unsigned i=0; i<N_cathode.size(); i++){
    flag |= Cathode[i]->Init();
    Event_ID.push_back(0);
  }
  if(!TPC_Only){
  for(unsigned i=0; i<N_HA2p.size(); i++){
      flag |= SM2p_HA[i]->Init();
      Event_ID.push_back(0);
    }
  }

  // ANLNext goes on to the event loop after a plain AS_ERROR here; stop the run instead.
  if(flag)  return AS_CRITICAL_ERROR_TO_FINALIZE;
  return AS_OK;
}

ANLStatus TPC_ReadData::mod_analyze(){
  if(root_tree_) return ReadROOT();
  ////////////////////////////////////////////////
  // ID check
  int loop_flag=0;
  unsigned max_id=0;
  do{
    int offset=0;

    if(is_evs_defined("Anode_Data")){
      for(unsigned i=0; i<N_anode.size(); i++){
	if(!loop_flag || (max_id!=Event_ID[i+offset])){
	  unsigned id;
	  int flag = Anode[i]->GetEventID(id);
	  if(flag == 3)
	    return AS_CRITICAL_ERROR_TO_FINALIZE;   // input not readable: not the end of the run
	  if(flag)
	    return AS_QUIT_ALL;
	  Event_ID[i+offset] = id;
	  if(id > max_id)  max_id = id;
	}
      }
      offset += N_anode.size();
    }

    if(is_evs_defined("Cathode_Data")){
      for(unsigned i=0; i<N_cathode.size(); i++){
	if(!loop_flag || (max_id!=Event_ID[i+offset])){
	  unsigned id;
	  int flag = Cathode[i]->GetEventID(id);
	  if(flag == 3)
	    return AS_CRITICAL_ERROR_TO_FINALIZE;   // input not readable: not the end of the run
	  if(flag)
	    return AS_QUIT_ALL;
	  Event_ID[i+offset] = id;
	  if(id > max_id)  max_id = id;
	}
      }
      offset += N_cathode.size();
    }

    if(is_evs_defined("ClearPulse80256")){
      for(unsigned i=0; i<N_HA2p.size(); i++){
	if(!loop_flag || (max_id!=Event_ID[i+offset])){
	  unsigned id;
	  int flag = SM2p_HA[i]->GetEventID(id);
	  if(flag)
	    return AS_QUIT_ALL;
	  Event_ID[i+offset] = id;
	  if(id > max_id)  max_id = id;
	}
      }
      offset += N_HA2p.size();
    }
  
    
    loop_flag = 1;
    for(unsigned i=0; i<Event_ID.size(); i++)
      if(Event_ID[i] != max_id){
	loop_flag = -1;
	set_evs("IDcheck_Loopback");
      }
  }while(loop_flag!=1);
  event_id_coincidence = max_id;
  sevt_id_ = next_sevt_id_++;
  
  ////////////////////////////////////////////////
  // Read Data...
  if(is_evs_defined("Anode_Data")){
    Read_Anode();
    set_evs("Anode_Data");
  }
  if(is_evs_defined("Cathode_Data")){
    Read_Cathode();
    set_evs("Cathode_Data");
  }
  if(is_evs_defined("ClearPulse80256")){
    Read_CP80256();
    set_evs("ClearPulse80256");
  }

  return AS_OK;
}

ANLStatus TPC_ReadData::mod_finalize(){
  int n_io_error = 0;
  // Anode / Cathode are not made when reading a raw ROOT (root_file)
  if(Anode)    for(unsigned i=0; i<N_anode.size(); i++)    if(Anode[i]->IOError())    n_io_error++;
  if(Cathode)  for(unsigned i=0; i<N_cathode.size(); i++)  if(Cathode[i]->IOError())  n_io_error++;
  if(n_io_error)
    std::cerr << "TPC_ReadData: ERROR: " << n_io_error << " boards had unreadable input; the output is incomplete" << std::endl;
  if(root_unreadable_)
    std::cerr << "TPC_ReadData: WARNING: " << root_unreadable_ << " unreadable rows of " << root_file_
              << " were skipped (broken baskets in the file; check it with scripts/check/check_root_holes.py)" << std::endl;
  if(is_evs_defined("ClearPulse80256") && SM2p_HA){
    for(unsigned i=0; i<N_HA2p.size(); i++){
      delete SM2p_HA[i];
    }
    delete [] SM2p_HA;
    SM2p_HA = nullptr;
  }
  CloseROOTInput();

  return AS_OK;   // (a plain AS_ERROR here would be ignored by ANLNext; mod_analyze already stopped the run)
}


TPC_ReadData::TPC_ReadData(){
  DataDir = "./";
  Reverse = 0;
  TPC_Only = false;
  UseNtime = false;
  Track_A = nullptr;  Track_C = nullptr;
}

TPC_ReadData::~TPC_ReadData(){
  CloseROOTInput();
  if(Anode){
    for(unsigned i=0; i<N_anode.size(); i++) delete Anode[i];
    delete [] Anode;
    Anode = nullptr;
  }
  if(Cathode){
    for(unsigned i=0; i<N_cathode.size(); i++) delete Cathode[i];
    delete [] Cathode;
    Cathode = nullptr;
  }
  if(SM2p_HA){
    for(unsigned i=0; i<N_HA2p.size(); i++) delete SM2p_HA[i];
    delete [] SM2p_HA;
    SM2p_HA = nullptr;
  }
  delete [] HA2p_OK; HA2p_OK = nullptr;
  delete [] HA2p_NG; HA2p_NG = nullptr;
  delete Track_A; Track_A = nullptr;
  delete Track_C; Track_C = nullptr;
}


