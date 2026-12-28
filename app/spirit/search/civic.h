// Indexed address lookup used by the ARM picker and the desktop ARM replay.
// Include after Destination, printable(), ensure() and coordinate() in the picker.
namespace civic {
using Words = vector<string>;
static bool digits(const string& s) {
    return !s.empty() && s.find_first_not_of("0123456789")==string::npos;
}
static Words words(const string& text){
    string ascii;
    for(size_t i=0;i<text.size();++i) {
        unsigned char c=text[i];
        if(c==0xc3 && i+1<text.size()){
            unsigned char v=text[++i] & 31;
            const char roman[]="AAAAAAACEEEEIIIIDNOOOOO OUUUUYBY";
            c=roman[v];
        }else if(c>=128){
            // Never turn an unsupported character into a different place name.
            if (text.compare(i,3,"\xe2\x80\x99")==0) {i+=2;continue;}
            throw std::runtime_error("Use Latin address text");
        }
        if(c>='a'&&c<='z')c-=32;
        if(c=='\'')continue;
        ascii+=((c>='A'&&c<='Z')||(c>='0'&&c<='9'))?char(c):' ';
    }
    std::istringstream stream(ascii);
    Words result;
    for(string word;stream>>word;)result.push_back(word);
    return result;
}
static string join(const Words& pieces,size_t start,size_t end,bool street=false) {
    static const char *pairs[][2]={
       {"NORTH","N"},{"SOUTH","S"},{"EAST","E"},{"WEST","W"},
       {"NORTHWEST","NW"},{"SOUTHWEST","SW"},{"NORTHEAST","NE"},{"SOUTHEAST","SE"},
       {"STREET","ST"},{"AVENUE","AVE"},{"DRIVE","DR"},{"ROAD","RD"},{"BOULEVARD","BLVD"},
       {"LANE","LN"},{"HIGHWAY","HWY"},{"PARKWAY","PKWY"},{"PLACE","PL"},{"CIRCLE","CIR"},
       {"COURT","CT"},{"TERRACE","TER"},{"TRAIL","TRL"},{"FREEWAY","FWY"},
       {"EXPRESSWAY","EXPY"},{"SQUARE","SQ"},{"CENTER","CTR"},{"PLAZA","PLZ"},
       {"MOUNTAIN","MTN"},{"MOUNT","MT"}};
    string out;
    for(size_t i=start;i<end;++i){
        string v=pieces[i];
        if(street)for(const auto& pair:pairs)if(v==pair[0]){v=pair[1];break;}
        if(i>start)out+=" ";
        out+=v;
    }
    return out;
}
static bool numbered(const string& text){
    size_t start=text.find_first_not_of(" ");
    if(start==string::npos || text[start]<'0'||text[start]>'9')return false;
    // A numbered street with an ordinal suffix is still a street prefix.
    size_t end=text.find_first_of(" ,",start);
    string token=text.substr(start,end-start);
    if(token.size()>=3 && digits(token.substr(0,token.size()-2))){
        auto suffix=token.substr(token.size()-2);
        for(char& c:suffix)if(c>='a'&&c<='z')c-=32;
        if(suffix=="ST"||suffix=="ND"||suffix=="RD"||suffix=="TH")return false;
    }
    return true;
}
static const struct Region{const char *code,*name,*country;} regions[]={
#include "regions.inc"
};
static string country_of(const string& region){
    for(const auto& r:regions)if(region==r.code)return r.country;
    return {};
}
static bool canadian_zip(const string& s){
    if(s.size()!=6)return false;
    for(size_t i=0;i<s.size();++i)
        if(i%2 ? !(s[i]>='0'&&s[i]<='9') : !(s[i]>='A'&&s[i]<='Z'))return false;
    return true;
}
struct AddressBook {
    sqlite3 *db=nullptr;
    sqlite3_stmt *lookup=nullptr;
    int remaining=250;
    AddressBook()=default;
    AddressBook(const AddressBook&)=delete;
    ~AddressBook(){sqlite3_finalize(lookup);sqlite3_close(db);}
    void open(const string& file,const char *sql=nullptr) {
        struct stat meta{};
        ensure(!lstat(file.c_str(),&meta) && S_ISREG(meta.st_mode) && meta.st_size>=4096,"Address index unavailable");
        ensure(sqlite3_open_v2(file.c_str(),&db,SQLITE_OPEN_READONLY|SQLITE_OPEN_NOMUTEX,nullptr)==SQLITE_OK,
               "Address index unavailable");
        sqlite3_limit(db,SQLITE_LIMIT_LENGTH,65536);
        sqlite3_progress_handler(db,1000,[](void* ctx){return --*static_cast<int*>(ctx)<=0?1:0;},&remaining);
        ensure(sqlite3_exec(db,"PRAGMA query_only=ON;PRAGMA trusted_schema=OFF;PRAGMA mmap_size=0;"
                             "PRAGMA cache_size=-768;PRAGMA temp_store=MEMORY;",nullptr,nullptr,nullptr)==SQLITE_OK,
               "Address index read failed");
        ensure(sqlite3_prepare_v2(db,"PRAGMA user_version",-1,&lookup,nullptr)==SQLITE_OK &&
               sqlite3_step(lookup)==SQLITE_ROW && sqlite3_column_int(lookup,0)==1,"Address index version");
        sqlite3_finalize(lookup);lookup=nullptr;
        if(sql)ensure(sqlite3_prepare_v2(db,sql,-1,&lookup,nullptr)==SQLITE_OK,"Invalid address table");
        else addresses(false);
    }
    void addresses(bool suffix,bool prefix=false){
        sqlite3_finalize(lookup);lookup=nullptr;
        string sql="SELECT number,street,city,region,postcode,lat,lon,country FROM addresses WHERE number=?1 AND ";
        // The by_number index narrows the search to this number and a full
        // word boundary. '!' sorts immediately after a space in the index.
        sql+=prefix?"street_key>=?2 AND street_key<?2||'~' ":suffix?
            "street_key>=?2||' ' AND street_key<?2||'!' AND substr(street_key,length(?2)+2) IN "
            "('ST','AVE','DR','RD','BLVD','LN','HWY','PKWY','PL','CIR','CT','TER','TRL','FWY','EXPY','SQ','PLZ','WAY') "
            :"street_key=?2 ";
        sql+="AND (?3='' OR city_key=?3) AND (?4='' OR postcode=?4 OR instr(postcode,'-')=6 AND substr(postcode,1,5)=?4 OR replace(postcode,' ','')=?4) "
             "AND (?5='' OR region=?5) LIMIT 60";
        ensure(sqlite3_prepare_v2(db,sql.c_str(),-1,&lookup,nullptr)==SQLITE_OK,"Invalid address table");
    }
    string field(int i) {
        const unsigned char *a=sqlite3_column_text(lookup,i);
        if(!a || !*a)return "";
        int size=sqlite3_column_bytes(lookup,i);
        ensure(size>0&&size<=128,"Invalid address");
        string s(reinterpret_cast<const char*>(a),size);
        ensure(printable(s),"Invalid address");
        return s;
    }
    void match(const string& number,const string& street,const string& city,const string& zip,
               const string& state,const string& nation,vector<Destination>& out){
        sqlite3_reset(lookup);
        int p=0;
        for(const string* v:{&number,&street,&city,&zip,&state})
            ensure(sqlite3_bind_text(lookup,++p,v->c_str(),int(v->size()),SQLITE_TRANSIENT)==SQLITE_OK,"Invalid address");
        int rc;
        while((rc=sqlite3_step(lookup))==SQLITE_ROW){
            auto n=field(0),s=field(1),town=field(2),region=field(3),postal=field(4);
            auto lat=field(5),lon=field(6);
            string country=field(7),known=country_of(region);
            if(country.empty())country=known;
            if(!nation.empty() && nation!=country)continue;
            if(n.empty()||s.empty()||(!country.empty()&&!known.empty()&&country!=known))continue;
            if(coordinate(lat,89)<=0 || coordinate(lon,180)>=0)continue;
            string detail=town;
            if(!region.empty())detail+=(detail.empty()?"":", ")+region;
            if(!postal.empty())detail+=(detail.empty()?"":" ")+postal;
            if(region.empty()&&!country.empty())detail+=(detail.empty()?"":", ")+country;
            if(detail.empty())continue; // Never offer a bare street with no locality.
            string label=n+" "+s+", "+detail;
            ensure(label.size()<=384,"Address label too long");
            if(std::none_of(out.begin(),out.end(),[&](const auto& d){
                return d.name==label && d.lat==lat && d.lon==lon;
            }))out.push_back({label,lat,lon});
        }
        ensure(rc==SQLITE_DONE,"Address lookup interrupted");
    }
};
static bool direction(const string& word){
    return word=="N"||word=="S"||word=="E"||word=="W"||
           word=="NE"||word=="NW"||word=="SE"||word=="SW";
}
static vector<Destination> query(const string& root,const string& input,double lat=0,double lon=0){
    auto tokens=words(input);
    ensure(tokens.size()>=2 && tokens.size()<=22,"Enter a house number and street");
    string number=tokens.front(),zip,region,nation;
    // Keep hyphenated house numbers intact. They do not name a range.
    const size_t start=input.find_first_not_of(' '),endnum=input.find_first_of(" ,",start);
    string literal=input.substr(start,endnum-start);
    for(auto &c:literal)if(c>='a'&&c<='z')c-=32;
    if(literal!=number){
        ensure(literal.find_first_not_of("0123456789-ABCDEFGHIJKLMNOPQRSTUVWXYZ")==string::npos,
               "Unrecognized house number");
        size_t extra=words(literal).size()-1;
        tokens.erase(tokens.begin()+1,tokens.begin()+1+extra);
        number=literal;
    }
    ensure(number.size()<=18 && number[0]>='0' && number[0]<='9' && tokens.size()>1,"Unrecognized house number");
    if(tokens.back()=="US"||tokens.back()=="USA"){nation="US";tokens.pop_back();}
    else if(tokens.back()=="CANADA"){nation="CA";tokens.pop_back();}
    else if(tokens.back()=="MEXICO" && tokens[tokens.size()-2]!="NEW" && tokens[tokens.size()-2]!="DE"){
        nation="MX";tokens.pop_back();
    }
    if(tokens.size()>3 && tokens.back().size()==4 && digits(tokens.back()) &&
       tokens[tokens.size()-2].size()==5 && digits(tokens[tokens.size()-2]))tokens.pop_back();
    if(tokens.size()>2 && tokens.back().size()==5 && digits(tokens.back())){
        zip=tokens.back();tokens.pop_back();
    }else if(tokens.size()>2 && canadian_zip(tokens.back())){
        zip=tokens.back();tokens.pop_back();
    }else if(tokens.size()>3 && canadian_zip(tokens[tokens.size()-2]+tokens.back())){
        zip=tokens[tokens.size()-2]+tokens.back();tokens.resize(tokens.size()-2);
    }
    const size_t split=input.find(',');
    size_t fixed=split==string::npos?0:words(input.substr(0,split)).size()-(words(literal).size()-1);
    if(fixed>tokens.size())fixed=0;
    size_t min=fixed>2?fixed:2;
    // Longest state/province suffix first. A supplied qualifier is mandatory.
    for(size_t n=4;n>=1 && region.empty();--n){
        if(tokens.size()<min+n)continue;
        // In "200 W Washington" the last word names the road, not a state.
        if(tokens.size()==2+n && direction(join(tokens,1,2,true)))continue;
        auto tail=join(tokens,tokens.size()-n,tokens.size());
        for(const auto& r:regions)if(tail==r.code || tail==r.name){
            if(!nation.empty() && nation!=r.country)return {};
            region=r.code;
            tokens.resize(tokens.size()-n);
            break;
        }
    }
    vector<Destination> results;
    if(tokens.size()<2)return results;
    // "Street City, AZ" has no comma between street and city. A comma
    // before an actual city still fixes the split and keeps it mandatory.
    if(fixed==tokens.size() && (!region.empty() || !zip.empty()))fixed=0;
    char digit=number[number.find_last_of("0123456789")];
    string file=root+"/addr/NA"+digit+".db";
    struct stat meta{};
    bool local=region=="AZ" || lstat(file.c_str(),&meta)!=0;
    AddressBook book;
    book.open(local?root+"/addr/AZ.db":file);
    // Keep the number and any supplied direction/locality mandatory.
    // Each variant uses a bounded index range, never a wildcard table scan.
    for(int pass=0;pass<3;++pass){
        if(pass)book.addresses(pass==1,pass==2);
        for(size_t end=tokens.size();end>=2;--end) {
            if(fixed && fixed!=end)continue;
            string street=join(tokens,1,end,true),city=join(tokens,end,tokens.size());
            auto first=street.substr(0,street.find(' '));
            bool directed=direction(first);
            if(directed && first==street)continue;
            auto name=directed?street.substr(first.size()+1):street;
            if(pass && name.size()<3)continue;
            // Expand a partial street only when the user has not also
            // supplied a city or postal code. Never prefix-match a house.
            if(pass==2 && (!city.empty() || !zip.empty() ||
                           digits(name) || name.substr(name.rfind(' ')+1).size()<3))continue;
            book.match(number,street,city,zip,region,nation,results);
            if(!directed){
                for(const char* part:{"N","S","E","W","NE","NW","SE","SW"})
                    book.match(number,string(part)+" "+street,city,zip,region,nation,results);
            }
            if(results.size()>=60)break;
        }
        if(!results.empty())break; // Never dilute an existing full-street match.
    }
    // Rank the candidates before truncating the displayed list. No GPS fix
    // means the original database order, never a guessed location.
    if(lat!=0 && lon!=0 && results.size()>1){
        double scale=std::cos(lat*0.017453292519943295);
        auto distance=[&](const Destination& d){
            double y=coordinate(d.lat,89)-lat, x=(coordinate(d.lon,180)-lon)*scale;
            return x*x+y*y;
        };
        std::stable_sort(results.begin(),results.end(),[&](const Destination& a,const Destination& b){
            return distance(a)<distance(b);
        });
    }
    if(results.size()>20)results.resize(20);
    return results;
}
static vector<Destination> position(const string& input){
    auto split=input.find(',');
    if(split==string::npos||input.find_first_not_of("+-0123456789., ")!=string::npos)return {};
    auto lat=input.substr(0,split),lon=input.substr(split+1);
    for(string* part:{&lat,&lon}){
        part->erase(0,part->find_first_not_of(" "));
        part->erase(part->find_last_not_of(" ")+1);
        ensure(part->find('.')!=string::npos && part->size()<=16,"Expected decimal coordinates");
    }
    double y=coordinate(lat,89),x=coordinate(lon,180);
    ensure(y>0 && x<0,"Outside the North American map");
    return {{"Coordinates, "+lat+"  "+lon,lat,lon}};
}
static vector<Destination> places(const string& root,const string& input,double lat=0,double lon=0){
    vector<Destination> results;
    auto tokens=words(input);
    string key=join(tokens,0,tokens.size());
    if(key.size()<3 || tokens.size()>20)return results;
    string file=root+"/addr/POI.db";
    struct stat info{};
    if(lstat(file.c_str(),&info))return results;
    bool near=lat!=0 && lon!=0;
    AddressBook book;
    const char *sql=near?
        "SELECT name,category,street,city,lat,lon FROM pois WHERE category=?1 "
        "AND lat BETWEEN ?2-?5 AND ?2+?5 AND lon BETWEEN ?3-?6 AND ?3+?6 "
        "ORDER BY ((lat-?2)*(lat-?2)+(lon-?3)*(lon-?3)*?4) LIMIT 15":
        "SELECT name,category,street,city,lat,lon FROM pois WHERE name_key>=?1 AND name_key<?2 LIMIT 15";
    book.open(file,sql);
    auto q=book.lookup;
    if(near)key=input;
    ensure(sqlite3_bind_text(q,1,key.c_str(),-1,SQLITE_TRANSIENT)==SQLITE_OK,"Place name");
    double c=std::cos(lat*0.017453292519943295);
    if(near){
        sqlite3_bind_double(q,2,lat);sqlite3_bind_double(q,3,lon);sqlite3_bind_double(q,4,c*c);
    }else{
        string high=key+"~";
        sqlite3_bind_text(q,2,high.c_str(),-1,SQLITE_TRANSIENT);
    }
    // Only stop early if every unseen point is farther than the last hit
    // in the same metric as ORDER BY. Share one progress limit across probes.
    for(double fraction:{0.0625,0.25,1.0}){
        const double dy=0.32*fraction, dx=0.38*fraction;
        if(near){
            ensure(sqlite3_bind_double(q,5,dy)==SQLITE_OK && sqlite3_bind_double(q,6,dx)==SQLITE_OK,"Place bounds");
        }
        int rc;
        double farthest=0;
        results.clear();
        while((rc=sqlite3_step(q))==SQLITE_ROW){
            string name=book.field(0),type=book.field(1),street=book.field(2),town=book.field(3);
            auto y=book.field(4),x=book.field(5);
            double a=coordinate(y,89)-lat,b=coordinate(x,180)-lon;
            farthest=a*a+b*b*c*c;
            std::replace(type.begin(),type.end(),'_',' ');
            if(type=="building")type="place";
            string detail=street.empty()?town:street+(town.empty()?"":", "+town);
            string label=name+", "+type+(detail.empty()?"":" · "+detail);
            if(label.size()<=420)results.push_back({label,y,x});
        }
        ensure(rc==SQLITE_DONE,"Place search interrupted");
        if(!near || fraction==1.0 || (results.size()==15 && farthest<std::min(dy*dy,dx*dx*c*c)))break;
        ensure(sqlite3_reset(q)==SQLITE_OK,"Place search reset");
    }
    return results;
}
} // namespace civic
