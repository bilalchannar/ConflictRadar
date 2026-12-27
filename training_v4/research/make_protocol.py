import json,datetime
old=json.load(open('handoff/protocols/all-repositories.json'))
R=[]
for e in old:
    s=e['provisional_split']
    role='benchmark_fresh_v3' if s=='fresh_test' else 'development'
    R.append(dict(repository=e['repository'],language_group=e['language_group'],role=role,origin=s))
new_dev={'Python':['numpy/numpy','astropy/astropy','pandas-dev/pandas','scrapy/scrapy','sphinx-doc/sphinx'],
'JavaScript-TypeScript':['emberjs/ember.js','less/less.js'],'Go':['moby/moby','docker/cli','containers/podman'],
'Rust':['alacritty/alacritty','hyperium/hyper'],'Java-JVM':['ReactiveX/RxJava'],
'Ruby':['Homebrew/brew','spree/spree','mastodon/mastodon'],'C-Cpp':['git/git','bitcoin/bitcoin','redis/redis'],'PHP':['symfony/symfony']}
sealed={'Python':['celery/celery','ipython/ipython'],'JavaScript-TypeScript':['babel/babel','mozilla/pdf.js'],
'Go':['traefik/traefik','opencontainers/runc'],'Rust':['diesel-rs/diesel'],'Java-JVM':['jruby/jruby'],'Ruby':['fastlane/fastlane'],'PHP':['composer/composer']}
for d,role in((new_dev,'development'),(sealed,'sealed_test_v4')):
    for l,ns in d.items():
        for n in ns:R.append(dict(repository=n,language_group=l,role=role,origin='v4'))
fam=lambda n:n.split('/')[0].lower()
dev={fam(r['repository']) for r in R if r['role']=='development'};te={fam(r['repository']) for r in R if r['role']!='development'}
assert not dev&te, dev&te
json.dump(dict(registered_at=datetime.datetime.now(datetime.UTC).isoformat(),max_cases_per_repository=3000,
 rule='Registered before cloning or labelling. sealed_test_v4 and benchmark_fresh_v3 never used for fitting, feature selection, model selection, calibration or thresholds. The original v1 test repositories were already viewed in v1/v2 and are retired to development.',
 repositories=R),open('protocol_v4.json','w'),indent=1)
print(len(R))
