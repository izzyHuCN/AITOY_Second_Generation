#include <algorithm>
#include <iostream>
#include <numeric>
#include <string>
#include <vector>
using namespace std;
double cost(const string &x,const string &y){
 if(x.empty() || y.empty())return 1;
 vector<int> v(y.size()+1);iota(v.begin(),v.end(),0);
 for(char a:x){
  int diag=v[0]++;
  for(size_t j=1;j<v.size();++j){
   int last=v[j];v[j]=min({v[j]+1,v[j-1]+1,diag+(a!=y[j-1])});diag=last;
  }
 }
 return double(v.back())/max(x.size(),y.size());
}
int main(){
 string x,y;vector<string> c(1000),p(1000);
 for(int i=0;i<1000;i++)if(!getline(cin,c[i])||!getline(cin,p[i]))return 2;
 while(getline(cin,x)&&getline(cin,y)){
  double best[3]={2,2,2};int top[3]={},ties[3]={};
  for(int i=0;i<1000;i++){
   double a=cost(x,c[i]),b=cost(y,p[i]),s[]={a,b,.5*(a+b)};
   for(int j=0;j<3;j++){
    if(s[j]+1e-10<best[j]){best[j]=s[j];top[j]=i;ties[j]=1;}
    else if(abs(best[j]-s[j])<1e-10)ties[j]++;
   }
  }
  for(int j=0;j<3;j++)cout<<top[j]<<" "<<best[j]<<" "<<ties[j]<<" ";
  cout<<"\n";
 }
}
