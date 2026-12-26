"""Rupiah as the React purchase screens write it, so one amount reads the same on both."""


def rupiah(minor):
    value=int(minor);whole,cents=divmod(abs(value),100)
    return ('−' if value<0 else '')+'Rp'+f'{whole:,}'.replace(',','.')+','+f'{cents:02}'


def isian(minor):
    """The same amount as a person would type it: no thousands separator."""
    whole,cents=divmod(int(minor),100)
    return str(whole)+(','+f'{cents:02}' if cents else '')


# The form engine's own `money` also serves stock and transfer forms.
JS=r'''
 const rupiah=n=>{let v=BigInt(String(n)),negative=v<0n;if(negative)v=-v;return(negative?'−':'')+'Rp'+(v/100n).toString().replace(/\B(?=(\d{3})+(?!\d))/g,'.')+','+(v%100n).toString().padStart(2,'0');};
'''
