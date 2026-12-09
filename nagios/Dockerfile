FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    apache2 \
    apache2-utils \
    bsd-mailx \
    nagios4 \
    nagios4-cgi \
    nagios-plugins-basic \
    && rm -rf /var/lib/apt/lists/*

RUN if grep -q '^status_file=' /etc/nagios4/nagios.cfg; then \
      sed -i 's|^status_file=.*|status_file=/var/lib/nagios4/status.dat|' /etc/nagios4/nagios.cfg; \
    else \
      echo 'status_file=/var/lib/nagios4/status.dat' >> /etc/nagios4/nagios.cfg; \
    fi \
    && if grep -q '^status_update_interval=' /etc/nagios4/nagios.cfg; then \
      sed -i 's|^status_update_interval=.*|status_update_interval=10|' /etc/nagios4/nagios.cfg; \
    else \
      echo 'status_update_interval=10' >> /etc/nagios4/nagios.cfg; \
    fi \
    && if ! grep -q '^cfg_dir=/etc/nagios4/conf.d$' /etc/nagios4/nagios.cfg; then \
      echo 'cfg_dir=/etc/nagios4/conf.d' >> /etc/nagios4/nagios.cfg; \
    fi \
    && a2enmod cgi \
    && a2enconf nagios4-cgi

COPY conf.d/ /etc/nagios4/conf.d/
COPY start-nagios.sh /usr/local/bin/start-nagios
RUN sed -i 's/\r$//' /usr/local/bin/start-nagios \
    && chmod 0755 /usr/local/bin/start-nagios

EXPOSE 80
ENTRYPOINT ["/usr/local/bin/start-nagios"]
