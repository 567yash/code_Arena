const charts=window.CodeArenaCharts;
if(window.Chart&&charts){
  Chart.defaults.color='#8291a6';
  Chart.defaults.font.family="Inter, sans-serif";
  Chart.defaults.font.size=10;
  const common={responsive:true,maintainAspectRatio:false,plugins:{legend:{labels:{color:'#92a0b4',boxWidth:8,boxHeight:8,usePointStyle:true,pointStyle:'circle'}},tooltip:{backgroundColor:'#101827',borderColor:'#344159',borderWidth:1,titleColor:'#f3f5fa',bodyColor:'#cbd5e1'}},scales:{x:{grid:{display:false},ticks:{color:'#8291a6'}},y:{beginAtZero:true,grid:{color:'#263247'},ticks:{precision:0,color:'#8291a6'}}}};
  const activity=document.querySelector('#activity-chart');
  if(activity)new Chart(activity,{type:'bar',data:{labels:charts.activity.labels,datasets:[{label:'Submissions',data:charts.activity.values,backgroundColor:'#8b5cf6b8',borderColor:'#a58af4',borderWidth:1,borderRadius:5,maxBarThickness:24}]},options:{...common,plugins:{...common.plugins,legend:{display:false}}}});
  const learning=document.querySelector('#learning-chart');
  if(learning)new Chart(learning,{type:'bar',data:{labels:charts.categories.map(x=>x.name),datasets:[{label:'Completed',data:charts.categories.map(x=>Number(x.completed||0)),backgroundColor:'#8b5cf6',borderRadius:4,stack:'levels'},{label:'Remaining',data:charts.categories.map(x=>Number(x.total||5)-Number(x.completed||0)),backgroundColor:'#273449',borderRadius:4,stack:'levels'}]},options:{...common,indexAxis:'y',scales:{x:{stacked:true,max:5,grid:{color:'#263247'},ticks:{stepSize:1,precision:0}},y:{stacked:true,grid:{display:false}}}}});
}
