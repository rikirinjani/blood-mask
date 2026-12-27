USE `synthetic`;
CREATE TABLE `t` (`shop` int NOT NULL, `born` date NOT NULL, UNIQUE KEY `uq_shop_born` (`shop`,`born`)) ENGINE=InnoDB;
INSERT INTO `t` VALUES (1,'1990-01-01'),(1,'1991-01-01');
