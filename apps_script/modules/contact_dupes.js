// "Possible duplicate" on the contact page: the other contacts the Duplicates page groups with this
// one (contact_dupes.py: same email, or same name; dismissed pairs left out). The Duplicates page
// sat off the rail, so a twin went unnoticed until it turned up twice in a list (FR call, 21 Dec 2026).
// Name → that contact; Review → the Duplicates page on its Contacts tab, where Merge lives.
function _cdupLine(p){
  var d=(p&&p.dups)||[];if(!d.length)return '';
  var why={email:'same email',name:'same name'};
  var who=d.slice(0,3).map(function(x){
    return '<a class="text-amber-900 underline cursor-pointer" onclick="go(\'contact\',\''+esc(x.contact_id)+'\')">'+esc(x.full_name||x.contact_id)+'</a>'+
      ' <span class="text-amber-700/80">('+esc(why[x.signal]||'similar')+(x.account?' · '+esc(x.account):'')+')</span>';}).join(', ');
  var more=d.length>3?' and '+(d.length-3)+' more':'';
  var review=_canEdit()?' · <a class="underline cursor-pointer" onclick="window._dupTab=\'contact\';go(\'dups\')">Review and merge</a>':'';
  return '<div class="mb-4 -mt-3 px-3 py-2 rounded-lg bg-amber-50 border border-amber-200 text-sm text-amber-900">Possible duplicate: '+who+more+review+'</div>';}
