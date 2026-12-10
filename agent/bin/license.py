#!/usr/bin/env python3
"""The license a dataset's source states, as the "source" block of metadata.json:
    license.py <url> <paper doi>
prints {"url", "license", "license_from"}. The license is an SPDX id (or
LicenseRef-NCBI-no-restrictions), or null when the source states none; it comes
only from the source's own metadata (Zenodo, figshare, GitHub, OSF, the
article's license for a PMC supplement, NCBI's data usage policy for GEO and
BioProject, DataCite as a fallback), never from a guess. license_from says
where it was found."""
import json, re, subprocess, sys

# The spellings the sources use, lower case; anything else is kept as it is.
SPDX = {
    'cc-by-4.0': 'CC-BY-4.0',
    'creative commons attribution 4.0 international public license': 'CC-BY-4.0',
    'cc-by-sa-4.0': 'CC-BY-SA-4.0',
    'cc0-1.0': 'CC0-1.0', 'cc-zero': 'CC0-1.0', 'cc0 1.0 universal': 'CC0-1.0', 'cc0': 'CC0-1.0',
    'mit': 'MIT',
    'gpl-2.0': 'GPL-2.0-only', 'gpl-3.0': 'GPL-3.0-only', 'gpl-3.0-or-later': 'GPL-3.0-or-later',
    # Europe PMC gives the article's license without a version.
    'cc by': 'CC-BY', 'cc by-sa': 'CC-BY-SA', 'cc by-nc': 'CC-BY-NC',
    'cc by-nc-sa': 'CC-BY-NC-SA', 'cc by-nc-nd': 'CC-BY-NC-ND', 'cc by-nd': 'CC-BY-ND',
}

# Not an SPDX license: NCBI's data usage policy (GEO, BioProject).
NCBI = 'LicenseRef-NCBI-no-restrictions'

def spdx(lic):
    return SPDX.get(lic.strip().lower(), lic.strip()) if lic else None

def get(url):
    r = subprocess.run(['curl', '-sSL', '--fail', '-m', '30', '-A', 'spatial-genome-data-license-check', url],
                       capture_output=True)
    return r.stdout.decode('utf-8', 'replace') if r.returncode == 0 else None

def license_of(url, doi):
    if m := re.search(r'zenodo\.org/records?/(\d+)|zenodo\.(\d+)', url):
        t = get(f'https://zenodo.org/api/records/{m[1] or m[2]}')
        if t: return (json.loads(t)['metadata'].get('license') or {}).get('id'), 'Zenodo record metadata'
        return None, 'Zenodo API unreachable'
    if m := re.search(r'figshare\.(\d+)', url):
        t = get(f'https://api.figshare.com/v2/articles/{m[1]}')
        if t: return (json.loads(t).get('license') or {}).get('name'), 'figshare record metadata'
        return None, 'figshare API unreachable'
    if m := re.search(r'github\.com/([^/]+/[^/#?.]+)', url):
        t = get(f'https://api.github.com/repos/{m[1]}')
        if t:
            lic = (json.loads(t).get('license') or {}).get('spdx_id')
            return (lic if lic and lic != 'NOASSERTION' else None), 'GitHub repository license file'
        return None, 'not a repository (organisation page?)'
    if m := re.search(r'osf\.io/(\w+)', url):
        t = get(f'https://api.osf.io/v2/nodes/{m[1]}/?embed=license')
        if t:
            d = json.loads(t)['data']
            lic = (((d.get('embeds') or {}).get('license') or {}).get('data') or {}).get('attributes', {}).get('name')
            return lic, 'OSF project license'
        return None, 'OSF API unreachable'
    if 'pmc.ncbi.nlm.nih.gov/articles/' in url or '/pmc/articles/' in url:
        t = get(f'https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=DOI:%22{doi}%22&format=json&resultType=core')
        lic = t and (json.loads(t)['resultList']['result'] or [{}])[0].get('license')
        return lic or None, "the article's license (Europe PMC)"
    # NCBI grants no license, but places no restrictions on use or distribution
    # and accepts no data with such restrictions (decided 2026-12-10 to host it).
    if 'ncbi.nlm.nih.gov/geo' in url:
        return NCBI, 'GEO disclaimer: NCBI places no restrictions on the use or distribution of GEO data; submitters may claim rights'
    if 'bioproject' in url:
        return NCBI, 'NCBI molecular data usage policy: no restrictions on use or distribution; submitters may claim rights'
    if '4dnucleome.org' in url: return None, '4DN data use guidelines (not a license)'
    return None, 'no machine-readable license'

def datacite(url):
    m = re.search(r'(10\.\d{4,}/[^\s?#]+)', url)
    t = m and get(f'https://api.datacite.org/dois/{m[1]}')
    if not t: return None
    r = [x.get('rightsIdentifier') or x.get('rights') for x in json.loads(t)['data']['attributes'].get('rightsList', [])]
    return r[0] if r else None

if __name__ == '__main__':
    url, doi = sys.argv[1], sys.argv[2]
    lic, how = license_of(url, doi)
    if not lic and (d := datacite(url)): lic, how = d, how + '; DataCite DOI record'
    print(json.dumps({'url': url, 'license': spdx(lic), 'license_from': how}))
