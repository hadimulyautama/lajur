import { initializeLegacyChoices } from './legacy/bridge';
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',initializeLegacyChoices,{once:true});else initializeLegacyChoices();
