// Explicit adapter contracts; no live connectivity, credentials or provider SDKs.
export const contracts=Object.freeze({
 identity:['register','verifyEmail','signIn','verifySession','refresh','revoke','resetPassword','deleteAccount'],
 billing:['createCheckout','verifyWebhook','fetchSubscription','cancelSubscription','refund','invoice'],
 storage:['put','get','delete','signedUrl'],
 email:['sendTransactional'],
 ai:['complete','estimateUsage'],
 connector:['connect','disconnect','health','pull','push','verifyWebhook'],
 monitoring:['captureError','metric','health']
});
export function bindProvider(kind,adapter,{approved=false}={}){
 if(!Object.hasOwn(contracts,kind))throw Error('Unknown provider kind');
 if(!approved)throw Error('Provider activation not approved');
 for(const method of contracts[kind])if(typeof adapter?.[method]!=='function')throw Error('Missing adapter method: '+method);
 return adapter;
}
// Product deployment must replace fixture identity/billing and validate provider SDKs.
// These contracts are specifications, not provider integrations.

