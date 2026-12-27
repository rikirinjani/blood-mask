USE `synthetic`;
CREATE TABLE `t` (`id` int NOT NULL, `phone` bigint DEFAULT NULL, PRIMARY KEY (`id`), UNIQUE KEY `uq_phone` (`phone`)) ENGINE=InnoDB;
INSERT INTO `t` VALUES (1,111),(2,222),(3,NULL);
