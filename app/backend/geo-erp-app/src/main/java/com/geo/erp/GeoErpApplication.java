package com.geo.erp;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.data.jpa.repository.config.EnableJpaAuditing;

@SpringBootApplication(scanBasePackages = "com.geo")
@EnableJpaAuditing
public class GeoErpApplication {

    public static void main(String[] args) {
        SpringApplication.run(GeoErpApplication.class, args);
    }
}
