USE `synthetic`;
CREATE TABLE `p` (`id` bigint NOT NULL, PRIMARY KEY (`id`)) ENGINE=InnoDB;
CREATE TABLE `c` (`id` int NOT NULL, `pid` bigint, PRIMARY KEY (`id`), CONSTRAINT `fk_c` FOREIGN KEY (`pid`) REFERENCES `p` (`id`)) ENGINE=InnoDB;
INSERT INTO `p` VALUES (10),(20);
INSERT INTO `c` VALUES (1,10),(2,20),(3,NULL);
