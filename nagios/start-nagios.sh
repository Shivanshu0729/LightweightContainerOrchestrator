#!/bin/sh
set -eu

password="${NAGIOSADMIN_PASSWORD:-change-me-before-exposing}"
htpasswd -bc /etc/nagios4/htpasswd.users nagiosadmin "$password"
chown root:www-data /etc/nagios4/htpasswd.users
chmod 0640 /etc/nagios4/htpasswd.users

nagios4 -v /etc/nagios4/nagios.cfg
service nagios4 start
exec apachectl -D FOREGROUND
