Name:           backupus
Version:        1.0
Release:        %{dist}
Summary:        Python backup script

License:        GPLv3+
URL:            https://github.com/jkortus/backupus
Source0:        backupus.py

BuildArch:      noarch
Requires:       python3 >=3.11

%description
Modular python backup script for keeping regular backups with defined
retention schedule.

%prep
# Nothing to prep

%build
# Nothing to build

%install
rm -rf %{buildroot}

# Create target directory
mkdir -p %{buildroot}/usr/bin

# Install script
install -D -m 0755 %{SOURCE0} %{buildroot}%{_bindir}/backup


%files
%{_bindir}/backup

%changelog
* Fri Feb 13 2026 jk <jk@spasitel.com> - 1.0-1
- Initial package

