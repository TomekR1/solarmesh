const fs=require('fs'),terser=require('terser'),CleanCSS=require('clean-css');
(async()=>{
 const html=fs.readFileSync('variants/sq6rt/panel.html','utf8');
 const js=html.split('<script>')[1].split('</script>')[0];
 const mini=await terser.minify(js,{compress:{passes:2},mangle:{toplevel:true,reserved:'command show el range65 focus65 offLines scheduled data reconnect live refresh report66'.split(' ')}});
 const css=new CleanCSS({level:1}).minify(html.split('<style>')[1].split('</style>')[0]);
 if(css.errors.length)throw Error(css.errors);
 process.stdout.write(html.replace(/^[ \t]+/gm,'').replace(/<style>[^]*?<\/style>/,()=>'<style>'+css.styles+'</style>').replace(/<script>[^]*?<\/script>/,()=>'<script>'+mini.code+'</script>'));
})()
