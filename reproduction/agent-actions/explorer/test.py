"""Exercise every view offline in an installed Playwright browser."""
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
import argparse, json, re, runpy
from playwright.sync_api import sync_playwright

D = Path(__file__).resolve().parent
ROOT = D.parent
URI = (ROOT/'explore.html').as_uri()

def main():
    config = argparse.ArgumentParser(description=__doc__)
    config.add_argument('--engine', choices=['chromium','webkit','firefox'],default='chromium')
    config.add_argument('--browser', type=Path)
    config.add_argument('--screens', type=Path, help='Optional local screenshot folder')
    o=config.parse_args()
    if not __debug__: raise SystemExit('Enable assertions for browser tests.')
    if o.screens:o.screens.mkdir(exist_ok=True,parents=True)
    data = runpy.run_path(str(D/'build.py'))['numbers']()
    with sync_playwright() as api:
        cfg={'executable_path':str(o.browser)}if o.browser else {}
        if o.engine=='chromium':cfg.update(args=['--disable-gpu','--disable-background-networking'])
        browser=getattr(api,o.engine).launch(headless=True,**cfg)
        ctx=browser.new_context(offline=True,locale='en-GB',timezone_id='UTC',viewport={'width':1360,'height':990})
        page=ctx.new_page()
        page.set_default_timeout(4500)
        errors=[];requests=[]
        page.on('pageerror',lambda x:errors.append(str(x)))
        page.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
        page.on('request',lambda r:requests.append(r.url) if r.url.split('#')[0]!=URI else None)
        page.goto(URI)
        sel=page.locator
        def content(css):return sel(css).inner_text().strip()
        def click(css):sel(css).click()
        def choose(key,value):sel('#'+key).select_option(value=value)
        def slider(key,value):
            sel('#'+key).evaluate("(el,v)=>{el.value=v;el.dispatchEvent(new Event('input',{bubbles:true}))}",value)
        def nav(key):
            click('nav a[href="#'+key+'"]')
            sel('#'+key).wait_for(state='visible')
            assert sel('main > section:visible').count()==1
            assert sel('nav a[aria-current="page"]').get_attribute('href')=='#'+key
            assert not re.search(r'NaN|Infinity|undefined',content('main'))
        def snap(key):
            if o.screens:page.screenshot(path=o.screens/(o.engine+'-'+key+'.png'),full_page=True)
        def rate(v):return format(v,'.2%').replace('-','−')
        assert not errors,errors
        assert '519 of 734' in content('#observerHits') and '63.02%' in content('#observerVolume')
        page.goto(URI+'#warning')
        sel('#warning').wait_for(state='visible')
        assert '544 of 734' in content('#reacted') and '74.81%' in content('#cover')
        assert '13' in content('#sideStats')
        page.goto(URI)
        page.reload()
        # WebKit on macOS can skip anchors by default when tabbing.
        if o.engine=='webkit':sel('.skip').focus()
        else:page.keyboard.press('Tab')
        assert page.evaluate("document.activeElement.className")=='skip'
        page.keyboard.press('Enter')
        assert page.evaluate("document.activeElement.id")=='main'
        for key in ('observer','warning','transfer','calls','versions','duration','waiting','generation','papers'):
            nav(key)
            if key in ('warning','transfer','duration','versions','waiting','generation','observer'):snap(key)
        assert sel('.library li').count()==14
        links=set()
        for link in sel('a[href]').all():
            value=link.get_attribute('href')
            if value.startswith('#'):continue
            uri=urlsplit(urljoin(URI,value))
            assert uri.scheme=='file'
            path=Path(unquote(uri.path))
            assert path.is_file(),path
            links.add(path.name)
        assert len(links)==17,links
        nav('observer')
        click('#observer details:first-of-type summary')
        for group,row in data['observer'].items():
            choose('observerGroup',group)
            for method,records in row.items():
                choose('observerCount',method)
                for kind in ('tool','strict','with_system'):
                    choose('observerGuard',kind)
                    entry=records[kind]
                    assert content('#observerShare')==rate(entry['tp']/entry['large'])
                    assert rate(entry['captured']/entry['volume']) in content('#observerVolume')
                    assert rate(entry['tp']/entry['flagged']) in content('#observerStats')
                for setname in ('reserved','trials'):
                    y=data['conditional'][setname][method]
                    assert str(y['tp'])+' of '+str(y['large']) in content('#observerPairs')
                assert ('MB' in content('#observerBytes'))==(method=='complete')
        nav('warning')
        for sample in data['risk']:
            choose('sample',sample)
            for limit in ('4096','8192','16384'):
                choose('threshold',limit)
                for rule in ('primary','ordinary_compact','time30','time60','time240','time480','extended'):
                    choose('rule',rule)
                    x=data['risk'][sample][limit+'_'+rule]
                    assert content('#detected')==rate(x['tp']/x['large'])
                    assert rate(x['captured']/x['volume']) in content('#cover')
        click('#warning summary')
        assert '48,315' in content('#calculation') and '8,318' in content('#calculation')
        sel('#grep').fill('5')
        assert 'cannot exceed' in content('#calculation')
        sel('#grep').fill('0')
        assert '8,317' in content('#calculation')
        nav('transfer')
        assert '30.67%' in content('#compare') and '418 of 420' in content('#compare')
        for method in ('standard','adjusted','results','bytes_plus','tokens_plus'):
            choose('est',method)
            for limit in ('4096','8192','16384'):
                choose('otherLimit',limit)
                for index,k in enumerate(['sonnet_56','opus_56','astra_63','opencode']):
                    d=data['models'][k]
                    row=d.get(method+'_'+limit,d['standard_'+limit])
                    values=sel('.comparison').nth(index).locator('.barline b').all_text_contents()
                    assert values==[rate(row['tp']/(row['tp']+row['fn'])),rate(row['taken']/row['volume'])]
        nav('calls')
        assert content('#share')=='11.11%'
        choose('syntax','json_best')
        assert content('#share')=='9.96%'
        choose('syntax','none')
        assert sel('#quotes').is_disabled() and content('#share')=='7.42%'
        choose('syntax','json_delta')
        assert content('#share')=='7.16%'
        choose('cohort','other'); slider('groups',0)
        assert content('#share')=='−2.00%'
        nav('versions')
        assert sel('.forced').count()==3 and '1 → 2' in content('#match')
        choose('case','repeat')
        assert sel('.forced').count()==2 and sel('.uncertain').count()==2
        click('#reverse')
        assert '2 → 3' in content('#match')
        sel('#old').fill('<x>\n');sel('#new').fill('<x>')
        assert sel('.forced').count()==0 and sel('#match x').count()==0
        sel('#new').fill('<x>\n')
        assert sel('.forced').count()==1
        sel('#new').fill('\n'*81)
        assert 'at most 80' in content('#match')
        sel('#new').fill('');sel('#old').fill('')
        assert '0 forced' in content('#match')
        click('#versions summary')
        assert '2,946 of 6,988' in content('#buffer')
        choose('capacity','64')
        assert '586 of' in content('#buffer')
        nav('duration')
        assert '5.48%' in content('#cost') and '92.56%' in content('#cost')
        slider('recovery',100)
        assert '11.92%' in content('#cost') and '−4.52%' in content('#cost')
        for band in ('wide','narrow'):
            choose('band',band)
            for policy in ('confirm','after','elapsed','timer','always'):
                choose('policy',policy)
                for lag in ('5','30','120','free'):
                    choose('lag',lag)
                    for model in data['term'].values():
                        row=model[band+'_'+policy]
                        assert all(rate(v) in content('#lagResult') for v in row['bounds'][lag])
                        assert rate((39*(row['convert']-row['forfeit'])-15*row['writes'])/model['baseline']) in content('#cost')
        nav('waiting')
        assert content('#waitShare')=='8.41%' and '40.289' in content('#waitNeed')
        assert content('#waitSeconds')=='30 s'
        for cohort, clock in data['clocks'].items():
            choose('waitCohort',cohort)
            for mode,q in clock['caps'].items():
                choose('waitMode',mode)
                levels=sorted(q['gain_by_cap_ms'],key=int)+[None]
                for index,cap in enumerate(levels):
                    slider('waitCap',index)
                    gain=q['maximum_ms'] if cap is None else q['gain_by_cap_ms'][cap]
                    assert content('#waitShare')==rate(gain/clock['clock']['duration_ms'])
                assert bool('No calls' in content('#waitNeed'))==(q['calls']==0)
        nav('generation')
        assert content('#genShare')=='11.11%' and content('#genTime')=='4.13%'
        click('#generation summary')
        assert '55.524' in content('#priceInfo') and '2.458' in content('#priceInfo')
        for cohort,clock in data['clocks'].items():
            choose('genCohort',cohort)
            total=clock['clock']['duration_ms']
            for mode,q in clock['edit'].items():
                choose('genMode',mode)
                assert content('#genShare')==rate(q['delta']/clock['generated'])
                for base in ('gain','visible','half'):
                    choose('genBase',base)
                    for launch in ('normal','delay_group','batch'):
                        choose('genLaunch',launch)
                        value=q[base]
                        def deferred(x):
                            return {'gain':x['batch'],'visible':x['visible_batch'],
                                'half':x['amount']*.5-(x['amount']-x['batch'])}[base]
                        if launch=='batch':value=deferred(q)
                        elif launch=='delay_group' and mode!='patch':
                            g=clock['edit']['group']
                            value+=deferred(g)-g[base]
                            if base=='gain':assert abs(value-q['delay_group'])<.001
                        assert content('#genTime')==rate(value/total),(cohort,mode,base,launch)
            for pct in clock['stages']['after']['gain_ms']:
                choose('uniform',pct)
                bars=sel('#phaseComparison .barline b').all_text_contents()
                assert bars==[rate(clock['stages'][k]['gain_ms'][pct]/total)
                              for k in ('first','after','stream','service')]
        page.goto(URI+'#missing')
        sel('#observer').wait_for(state='visible')
        page.reload()
        for width in (320,375,768,1024,1360):
            page.set_viewport_size(dict(width=width,height=860))
            for key in ('observer','warning','transfer','calls','versions','duration','waiting','generation','papers'):
                nav(key)
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),(key,width)
                if width==375 and key in ('warning','calls','versions','waiting','generation','observer'):snap('small-'+key)
        assert not errors and not requests,(errors,requests)
        browser.close()
        print(o.engine,'offline OK, 9 panels, 17 file links, 5 widths and all comparison cells')
if __name__=='__main__':main()
